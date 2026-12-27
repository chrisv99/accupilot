"""Eén vaste lus: meten, tellen, beslissen en hooguit één commando sturen."""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import asdict, dataclass, fields
from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.components.logbook import async_log_entry
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import VerbindingFout, ZendureApi
from .const import (
    CONF_FASE_SPANNING,
    CONF_FASE_STROOM,
    CONF_IP,
    CONF_MAX_FASESTROOM,
    CONF_P1,
    CONF_START_EXPORT,
    CONF_START_IMPORT,
    DOMAIN,
    NAAM,
)
from .kern.model import (
    Besluit,
    Fase,
    Instellingen,
    Meting,
    Modus,
    Opdracht,
    Rapport,
)
from .kern.regelaar import Regelaar
from .kern.tellers import Tellers

_LOGGER = logging.getLogger(__name__)

OPSLAAN_ELKE = 300  # s
DETAILS_BEWAREN = 48 * 3600  # s
# De wifi van de batterij laat wel eens een pakketje vallen. Pas als het zo vaak
# achter elkaar misgaat, is het een probleem.
POGINGEN = 3
HERHAAL_PAUZE = 1  # s
# Liep er voor een herstart een opdracht, dan komt er meestal snel een nieuwe.
# Zo lang staat de batterij stil in plaats van even de eigen modus te volgen.
WACHT_NA_HERSTART = 60  # s
RUST = {"inputLimit": 0, "outputLimit": 0, "smartMode": 0}

type ZendureConfigEntry = ConfigEntry[ZendureCoordinator]


@dataclass
class Toestand:
    """Alles wat de entiteiten laten zien."""

    rapport: Rapport
    besluit: Besluit
    p1: float | None


@dataclass
class LopendeOpdracht:
    """Tijdelijke opdracht, bijvoorbeeld van de batterijstrategie."""

    opdracht: Opdracht
    eind: float
    reden: str


class ZendureCoordinator(DataUpdateCoordinator[Toestand]):
    """Verbindt de rekenkern met Home Assistant en de batterij."""

    config_entry: ZendureConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ZendureConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=NAAM,
            update_interval=timedelta(seconds=5),
        )
        self.api = ZendureApi(async_get_clientsession(hass), entry.data[CONF_IP])
        self.regelaar = Regelaar()
        self.inst = Instellingen()
        self.tellers = Tellers()
        self.modus = Modus.STANDBY
        self.sturing = False
        self.bijladen = False
        self.uitgebreide_log = True
        self.externe_opdrachten = True
        self._negeren_gemeld = False
        self.lopend: LopendeOpdracht | None = None
        self._wacht_tot: float | None = None  # wachten op een opdracht na herstart
        self.laatste_actie: str | None = None
        self.laatste_actie_tijd: float | None = None
        self.ruw: dict[str, Any] = {}
        self.details: deque[list[Any]] = deque(maxlen=40000)
        # Instellingen die in RAM zijn gezet en nog naar Flash moeten.
        self._naar_flash: dict[str, int] = {}
        self._metingen: dict[str, Meting] = {}
        self._lezen_mislukt = 0
        self._schrijven_mislukt = 0
        self._gelogd_vermogen = 0
        self._slot = asyncio.Lock()
        self._opslag: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.toestand")
        self._detailopslag: Store[list[Any]] = Store(hass, 1, f"{DOMAIN}.details")
        self._opgeslagen = time.time()

    # ── Opslag ─────────────────────────────────────────────────────────────

    async def async_laden(self) -> None:
        """Zet instellingen, tellers en modus terug na een herstart."""
        data = await self._opslag.async_load()
        if data is None:
            bron = self.config_entry.data
            self.tellers.energie_import = bron.get(CONF_START_IMPORT) or 0.0
            self.tellers.energie_export = bron.get(CONF_START_EXPORT) or 0.0
            self.inst.max_fasestroom = bron.get(
                CONF_MAX_FASESTROOM, self.inst.max_fasestroom
            )
        else:
            bekend = {f.name for f in fields(Instellingen)}
            self.inst = Instellingen(
                **{k: v for k, v in data["instellingen"].items() if k in bekend}
            )
            self.tellers = Tellers.van_dict(data["tellers"])
            self.modus = Modus(data["modus"])
            self.sturing = data["sturing"]
            self.bijladen = data["bijladen"]
            self._naar_flash = data.get("naar_flash", {})
            self.uitgebreide_log = data.get("uitgebreide_log", True)
            self.externe_opdrachten = data.get("externe_opdrachten", True)
            if self.externe_opdrachten and data.get("opdracht_liep", False):
                self._wacht_tot = time.time() + WACHT_NA_HERSTART
                self.log("⏳ Na de herstart: wacht op een nieuwe opdracht")
        # Een oud handmatig vermogen mag na een herstart niet vanzelf starten.
        self.inst.handmatig_vermogen = 0
        self.details.extend(await self._detailopslag.async_load() or [])
        self._zet_interval()

    async def async_opslaan(self, met_details: bool = False) -> None:
        """Bewaar alles wat een herstart moet overleven."""
        self._opgeslagen = time.time()
        await self._opslag.async_save(
            {
                "instellingen": asdict(self.inst),
                "tellers": self.tellers.als_dict(),
                "modus": self.modus.value,
                "sturing": self.sturing,
                "bijladen": self.bijladen,
                "naar_flash": self._naar_flash,
                "uitgebreide_log": self.uitgebreide_log,
                "externe_opdrachten": self.externe_opdrachten,
                "opdracht_liep": self.lopend is not None or self.wacht_op_opdracht,
            }
        )
        if met_details:
            await self._detailopslag.async_save(list(self.details))

    def _zet_interval(self) -> None:
        self.update_interval = timedelta(seconds=self.inst.regelinterval)

    # ── Metingen uit Home Assistant ────────────────────────────────────────

    def _meting(self, sleutel: str) -> Meting | None:
        """Lees een ingestelde sensor; None als hij niet is ingesteld."""
        entity_id = self.config_entry.data.get(sleutel)
        if not entity_id:
            return None
        vorige = self._metingen.get(sleutel, Meting())
        staat = self.hass.states.get(entity_id)
        if staat is None or staat.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            meting = Meting(None, vorige.tijd)
        else:
            try:
                waarde = float(staat.state)
            except ValueError:
                meting = Meting(None, vorige.tijd)
            else:
                if (
                    staat.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
                    == UnitOfPower.KILO_WATT
                ):
                    waarde *= 1000
                # last_reported loopt door als de waarde gelijk blijft. Zo is
                # een stabiel verbruik te onderscheiden van een bevroren meter.
                meting = Meting(waarde, staat.last_reported.timestamp())
        self._metingen[sleutel] = meting
        return meting

    def _fase(self) -> Fase | None:
        stroom = self._meting(CONF_FASE_STROOM)
        if stroom is None:
            return None
        spanning = self._meting(CONF_FASE_SPANNING)
        volt = spanning.waarde if spanning else None
        return Fase(stroom, volt if volt and 180 < volt < 280 else 230)

    @property
    def fasebewaking(self) -> bool:
        """Is er een fasemeting ingesteld?"""
        return bool(self.config_entry.data.get(CONF_FASE_STROOM))

    # ── De lus ─────────────────────────────────────────────────────────────

    @property
    def wacht_op_opdracht(self) -> bool:
        """Staat de batterij na een herstart stil tot er een opdracht komt?"""
        return self._wacht_tot is not None

    def actuele_opdracht(self, nu: float) -> Opdracht:
        """De tijdelijke opdracht, of anders de gekozen modus."""
        if self._wacht_tot is not None:
            if nu < self._wacht_tot:
                return Opdracht(Modus.STANDBY)
            self._wacht_tot = None
            self.log(f"⌛ Geen opdracht gekregen, modus {self.modus} geldt")
        if self.lopend and nu >= self.lopend.eind:
            self.lopend = None
            self.log(f"⌛ Opdracht afgelopen, terug naar {self.modus}")
        return self.lopend.opdracht if self.lopend else Opdracht(self.modus)

    async def _async_update_data(self) -> Toestand:
        async with self._slot:
            try:
                rapport, self.ruw = await self.api.lees()
            except VerbindingFout as fout:
                self._lezen_mislukt += 1
                if self._lezen_mislukt < POGINGEN and self.data is not None:
                    _LOGGER.debug("Uitlezen mislukt: %s", fout)
                    return self.data
                if self._lezen_mislukt == POGINGEN:
                    self.log(f"⚠️ Batterij {POGINGEN} keer achter elkaar onbereikbaar")
                raise UpdateFailed(f"Batterij niet bereikbaar: {fout}") from fout
            if self._lezen_mislukt >= POGINGEN:
                self.log("Batterij is weer bereikbaar")
            self._lezen_mislukt = 0
            return await self._stap(rapport)

    async def _stap(self, rapport: Rapport) -> Toestand:
        nu = time.time()
        p1 = self._meting(CONF_P1) or Meting()
        dag = dt_util.now().date().isoformat()
        self.tellers.bijwerken(nu, dag, rapport)
        opdracht = self.actuele_opdracht(nu)
        besluit = self.regelaar.stap(
            nu,
            rapport,
            p1,
            opdracht,
            self.inst,
            fase=self._fase(),
            bijladen_aan=self.bijladen,
            meelezen=not self.sturing,
        )
        if self.wacht_op_opdracht and not besluit.vermogen:
            besluit.reden = "wacht op een opdracht na de herstart"
        for tekst in besluit.gebeurtenissen:
            self.log(tekst)
        if besluit.handmatig_verlopen:
            self.inst.handmatig_vermogen = 0
            self.log("⌛ Maximale duur van handmatig bereikt, vermogen op 0 W")
        if besluit.commando:
            verstuurd = await self._stuur(rapport, besluit)
        else:
            verstuurd = False
            if self.regelaar.op_stand:
                self._schrijven_gelukt()
        if self._schrijven_mislukt >= POGINGEN:
            besluit.problemen.append("Commando's komen niet aan")
        self._log_bijstelling(besluit, verstuurd or not self.sturing)
        self._bewaar_detail(nu, rapport, p1, besluit)
        if nu - self._opgeslagen >= OPSLAAN_ELKE:
            await self.async_opslaan()
        return Toestand(rapport, besluit, p1.waarde)

    def _log_bijstelling(self, b: Besluit, uitgevoerd: bool) -> None:
        """Log een ander vermogen; starten en stoppen staan al in de log."""
        if b.fase_voorzorg:
            return  # de batterij doet zelf al minder: er verandert niets
        if b.gebeurtenissen or not b.vermogen:
            self._gelogd_vermogen = b.vermogen
        elif uitgevoerd and b.vermogen != self._gelogd_vermogen:
            self._gelogd_vermogen = b.vermogen
            if self.uitgebreide_log:
                wat = "🔋 Laden" if b.vermogen > 0 else "⚡ Ontladen"
                fase = ", begrensd door de fase" if "door de fase" in b.reden else ""
                self._logboek(f"{wat} bijgesteld naar {abs(b.vermogen)} W{fase}")

    def _schrijven_gelukt(self) -> None:
        if self._schrijven_mislukt >= POGINGEN:
            self.log("Commando's komen weer aan")
        self._schrijven_mislukt = 0

    async def _stuur(self, rapport: Rapport, besluit: Besluit) -> bool:
        """Verstuur het commando; mislukt het, dan volgt het de volgende ronde."""
        commando = dict(besluit.commando or {})
        if besluit.naar_flash:
            commando |= self._naar_flash
        try:
            await self.api.schrijf(rapport.sn, commando)
        except VerbindingFout as fout:
            self.regelaar.commando_mislukt()
            self._schrijven_mislukt += 1
            if self._schrijven_mislukt == POGINGEN:
                _LOGGER.warning("Commando's komen niet aan: %s", fout)
                self.log(f"⚠️ Commando {POGINGEN} keer achter elkaar niet aangekomen")
            else:
                _LOGGER.debug("Commando niet aangekomen: %s", fout)
            return False
        self._schrijven_gelukt()
        if besluit.naar_flash:
            self.tellers.flash_totaal += 1
            self._naar_flash = {}
        return True

    async def _schrijf_direct(self, waarden: dict[str, int]) -> Rapport:
        """Lees en schrijf buiten de lus om, met enkele pogingen."""
        for poging in range(1, POGINGEN + 1):
            try:
                rapport, _ = await self.api.lees()
                await self.api.schrijf(rapport.sn, waarden)
            except VerbindingFout:
                if poging == POGINGEN:
                    raise
                await asyncio.sleep(HERHAAL_PAUZE)
            else:
                break
        return rapport

    def _bewaar_detail(self, nu: float, r: Rapport, p1: Meting, b: Besluit) -> None:
        """Onthoud elke wijziging van het vermogen, 48 uur lang."""
        if self.details and self.details[-1][4] == b.vermogen:
            return
        moment = dt_util.utc_from_timestamp(nu).isoformat(timespec="seconds")
        self.details.append(
            [
                moment,
                p1.waarde,
                r.vermogen,
                r.soc,
                b.vermogen,
                b.reden[:1].upper() + b.reden[1:],
            ]
        )
        grens = dt_util.utc_from_timestamp(nu - DETAILS_BEWAREN).isoformat()
        while self.details and self.details[0][0] < grens:
            self.details.popleft()

    def log(self, tekst: str) -> None:
        """Zet een gebeurtenis in het logboek en in 'Laatste actie'."""
        self.laatste_actie = self._logboek(tekst)[:255]
        self.laatste_actie_tijd = time.time()

    def _logboek(self, tekst: str) -> str:
        if not self.sturing:
            tekst = f"(meelezen) {tekst}"
        async_log_entry(self.hass, NAAM, tekst, DOMAIN, "select.accupilot_modus")
        return tekst

    # ── Bediening ──────────────────────────────────────────────────────────

    async def async_bijwerken(self) -> None:
        """Bewaar een wijziging en voer hem meteen uit."""
        await self.async_opslaan()
        await self.async_refresh()

    async def async_zet_modus(self, modus: Modus) -> None:
        """Kies een modus. Loopt er een opdracht, dan wint de eigen keuze blijvend."""
        overruled = self.wacht_op_opdracht or (
            self.lopend is not None and time.time() < self.lopend.eind
        )
        if self.modus == Modus.HANDMATIG != modus:
            self.inst.handmatig_vermogen = 0
        self.modus = modus
        self.lopend = self._wacht_tot = None
        self.log(f"⚙️ Modus gekozen: {modus}")
        if overruled:
            self._externe_opdrachten_uit()
        await self.async_bijwerken()

    async def async_zet_sturing(self, aan: bool) -> None:
        """Zet de sturing aan, of laat de batterij stilstaan en los."""
        if aan == self.sturing:
            return
        async with self._slot:
            if not aan:
                await self._naar_rust()
            self.regelaar.reset()
            self._schrijven_mislukt = 0
            if aan:
                self.sturing = True
                self.log("▶️ Sturing aangezet")
            else:
                self.log("⏸️ Sturing uitgezet, batterij staat stil")
                self.sturing = False
        await self.async_bijwerken()

    async def _naar_rust(self) -> None:
        """Zet de batterij op 0 W in Flash."""
        try:
            await self._schrijf_direct(RUST | self._naar_flash)
        except VerbindingFout as fout:
            raise HomeAssistantError(
                "De batterij antwoordt niet en is dus niet gestopt. De sturing blijft "
                f"aan; probeer het opnieuw. ({fout})"
            ) from fout
        self.tellers.flash_totaal += 1
        self._naar_flash = {}

    async def async_zet_instelling(self, sleutel: str, waarde: float) -> None:
        """Wijzig een instelling van de integratie."""
        nieuw = Instellingen(**{**asdict(self.inst), sleutel: waarde})
        if fout := nieuw.controleer():
            raise ServiceValidationError(fout)
        setattr(self.inst, sleutel, waarde)
        self._zet_interval()
        await self.async_bijwerken()

    async def async_standaardwaarden(self) -> None:
        """Zet de regelinstellingen terug naar de standaard."""
        self.inst = Instellingen(max_fasestroom=self.inst.max_fasestroom)
        self._zet_interval()
        self.log("⚙️ Standaardwaarden teruggezet")
        await self.async_bijwerken()

    async def async_zet_bijladen(self, aan: bool) -> None:
        """Zet het bijladen onder het minimum aan of uit."""
        self.bijladen = aan
        await self.async_bijwerken()

    def _externe_opdrachten_uit(self) -> None:
        self.externe_opdrachten = False
        self._negeren_gemeld = False
        self.lopend = self._wacht_tot = None
        self.log(f"✋ Externe opdrachten uit, modus {self.modus} geldt")

    async def async_zet_externe_opdrachten(self, aan: bool) -> None:
        """Sta opdrachten van buiten toe, of stop en negeer ze."""
        if aan == self.externe_opdrachten:
            return
        if aan:
            self.externe_opdrachten = True
            self.log("📋 Externe opdrachten weer toegestaan")
        else:
            self._externe_opdrachten_uit()
        await self.async_bijwerken()

    async def async_zet_uitgebreide_log(self, aan: bool) -> None:
        """Log ook elke bijstelling van het vermogen, of alleen start en stop."""
        self.uitgebreide_log = aan
        await self.async_bijwerken()

    async def async_zet_apparaat(self, veld: str, waarde: int, tekst: str) -> None:
        """Wijzig een instelling in de batterij zelf."""
        if not self.sturing:
            raise ServiceValidationError(
                "Zet eerst 'Sturing' aan. Tijdens het meelezen verandert de "
                "integratie niets aan de batterij."
            )
        async with self._slot:
            try:
                rapport = await self._schrijf_direct({veld: waarde})
            except VerbindingFout as fout:
                raise HomeAssistantError(
                    f"Niet gelukt, de batterij antwoordt niet: {fout}"
                ) from fout
            if rapport.smart_mode == 1:
                self._naar_flash[veld] = waarde
        self.log(f"⚙️ {tekst}")
        await self.async_bijwerken()

    async def async_geef_opdracht(
        self, opdracht: Opdracht, duur: timedelta, reden: str
    ) -> None:
        """Voer tijdelijk iets anders uit dan de gekozen modus."""
        if not self.externe_opdrachten:
            # Een strategie herhaalt haar opdracht steeds: meld het één keer.
            if not self._negeren_gemeld:
                self._negeren_gemeld = True
                self.log(f"✋ Opdracht genegeerd: {opdracht.modus}")
            return
        nieuw = self.lopend is None or self.lopend.opdracht != opdracht
        eind = time.time() + duur.total_seconds()
        self._wacht_tot = None
        self.lopend = LopendeOpdracht(opdracht, eind, reden)
        if nieuw:
            watt = "" if opdracht.vermogen is None else f" {opdracht.vermogen:.0f} W"
            self.log(
                f"📋 Opdracht: {opdracht.modus}{watt}"
                + (f" ({reden})" if reden else "")
            )
        await self.async_refresh()

    async def async_stop_opdracht(self) -> None:
        """Ga terug naar de gekozen modus."""
        if self.lopend or self.wacht_op_opdracht:
            self.lopend = self._wacht_tot = None
            self.log(f"📋 Opdracht gestopt, terug naar {self.modus}")
            await self.async_refresh()

    async def async_zet_tellers(
        self, energie_import: float | None, energie_export: float | None
    ) -> None:
        """Neem tellerstanden over, bijvoorbeeld van een ander pakket."""
        if energie_import is not None:
            self.tellers.energie_import = energie_import
        if energie_export is not None:
            self.tellers.energie_export = energie_export
        self.log("⚙️ Tellerstanden aangepast")
        await self.async_bijwerken()

    async def async_afsluiten(self) -> None:
        """Laat de batterij stilstaan: hierna let er niemand meer op."""
        async with self._slot:
            if self.sturing:
                try:
                    await self._naar_rust()
                except HomeAssistantError as fout:
                    _LOGGER.error("Batterij niet gestopt bij afsluiten: %s", fout)
            await self.async_opslaan(met_details=True)
