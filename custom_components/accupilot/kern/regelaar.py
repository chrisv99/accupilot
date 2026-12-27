"""De regelaar: van meting naar hooguit één commando per stap.

Volgorde in elke stap: wens van de modus, SOC-bijladen, SOC-grenzen, maximale
vermogens, fasebewaking en daarna pas het commando. Een beveiliging kan dus
nooit worden overgeslagen doordat een andere regel eerder aan de beurt was.
"""

from __future__ import annotations

from .model import (
    NOM_MODI,
    Besluit,
    Fase,
    Instellingen,
    Meting,
    Modus,
    Opdracht,
    Rapport,
)

STIL = 30  # W; daaronder geldt de batterij als stilstaand
STARTFACTOR = 0.75  # eerste stap van nul op de meter, tegen doorschieten
FASE_STIJGING = 200  # W per stap waarmee een begrensd vermogen terugkomt
# Blijft de batterij verder dan dit onder de grens (bijvoorbeeld bijna vol), dan
# remt de fase niet echt. De tweede waarde geldt als de melding er al staat.
FASE_REMT, FASE_REMT_NOG = 300, 600  # W
INREGELEN = 2  # s die de batterij nodig heeft om een commando uit te voeren
FLASH_WACHT = 60  # s tussen twee pogingen om naar Flash te gaan
BEVESTIGEN_NA = 3  # zoveel keer niet uitgevoerd = probleem

LADEN, STILSTAND, ONTLADEN = 1, 0, -1


def _teken(w: float) -> int:
    return (w > 0) - (w < 0)


class Regelaar:
    """Houdt bij wat de batterij doet en beslist wat hij moet doen."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Begin opnieuw, bijvoorbeeld na het aanzetten van de sturing."""
        self._kalibreerde = False
        self._gemeld_w = 0  # laatste vermogen waarvan start of stop in de log staat
        self._richting = STILSTAND  # richting van nul op de meter
        self._vorige_richting = STILSTAND
        self._gestopt: float | None = None
        self._nom_w = 0
        self._te_laag_sinds: float | None = None
        self._rust_sinds: float | None = None
        self._p1_gebruikt: float | None = None
        self._commando_tijd: float | None = None
        self._vermogen_bij_commando = 0
        self._begin: float | None = None
        self._verwacht: dict[str, int] | None = None
        self._niet_bevestigd = 0
        self._flash_tijd: float | None = None
        self._fase_begrensd = False
        self._laatste_w = 0
        self._bijladen = False
        self._handmatig: tuple[float, float] | None = None  # (vermogen, sinds)
        self._laatste_modus: Modus | None = None
        self._actief: dict[str, str] = {}

    # ── Meldingen ──────────────────────────────────────────────────────────

    def _meld(self, b: Besluit, sleutel: str, aan: str | None, uit: str | None) -> None:
        """Log alleen het begin en het einde van een situatie.

        Zonder `uit` vervalt de melding stil: de situatie speelt niet meer.
        """
        if aan and sleutel not in self._actief:
            b.gebeurtenissen.append(aan)
            self._actief[sleutel] = aan
        elif not aan and self._actief.pop(sleutel, None) and uit:
            b.gebeurtenissen.append(uit)

    # ── Eén stap ───────────────────────────────────────────────────────────

    def stap(
        self,
        nu: float,
        r: Rapport,
        p1: Meting,
        opdracht: Opdracht,
        inst: Instellingen,
        *,
        fase: Fase | None = None,
        bijladen_aan: bool = False,
        meelezen: bool = False,
    ) -> Besluit:
        """Bepaal wat de batterij nu moet doen."""
        b = Besluit()
        # Tijdens het kalibreren laten we de batterij met rust: alleen rekenen.
        if r.kalibreren != self._kalibreerde:
            self._kalibreerde = r.kalibreren
            b.gebeurtenissen.append(
                "🔧 Batterij kalibreert, Accupilot stuurt niets"
                if r.kalibreren
                else "🔧 Kalibreren klaar, Accupilot stuurt weer"
            )
        meelezen = meelezen or r.kalibreren
        if self._begin is None:
            self._begin = nu
        if not meelezen:
            self._controleer_vorig_commando(b, r)
        if opdracht.modus != self._laatste_modus:
            if opdracht.modus not in NOM_MODI:
                self._stop_nom(nu)
            self._laatste_modus = opdracht.modus

        mag_laden = r.soc_limiet != 1 and (
            r.soc < r.max_soc or (self._laatste_w > 0 and r.soc == r.max_soc)
        )
        mag_ontladen = r.soc_limiet != 2 and r.soc > r.min_soc

        w = self._wens(b, nu, r, p1, opdracht, inst, mag_laden, mag_ontladen, meelezen)
        w = self._bijlaadwens(b, r, w, opdracht.modus, inst, bijladen_aan)
        w = self._soc_grenzen(b, r, w, mag_laden, mag_ontladen)
        w = self._maximum(r, w, opdracht.modus, inst)
        w = self._fasegrens(b, nu, r, w, inst, fase)

        self._laatste_w = b.vermogen = w
        # Tijdens het kalibreren is w alleen berekend: niet als actie melden.
        # Stuurt Accupilot daarna weer, dan komt de start alsnog in de log.
        oud = self._gemeld_w
        self._gemeld_w = 0 if r.kalibreren else w
        if not r.kalibreren and _teken(w) != _teken(oud):
            b.gebeurtenissen.append(
                {
                    LADEN: f"🔋 Laden gestart met {w} W",
                    ONTLADEN: f"⚡ Ontladen gestart met {-w} W",
                    STILSTAND: "⏹️ Laden gestopt" if oud > 0 else "⏹️ Ontladen gestopt",
                }[_teken(w)]
                + f": {b.reden}"
            )
        self._maak_commando(b, nu, r, w, inst, meelezen)
        if r.kalibreren:
            b.reden = (
                f"Kalibreren, niet gestuurd ({b.reden})"
                if b.reden
                else "Kalibreren, niet gestuurd"
            )
        return b

    def _weg(self, nu: float, meting: Meting, inst: Instellingen) -> bool:
        """Is er te lang geen meting? Vlak na een start geldt uitstel."""
        laatste = self._begin if meting.tijd is None else meting.tijd
        return nu - laatste > inst.p1_wachttijd

    # ── Wens van de modus ──────────────────────────────────────────────────

    def _wens(
        self,
        b: Besluit,
        nu: float,
        r: Rapport,
        p1: Meting,
        opdracht: Opdracht,
        inst: Instellingen,
        mag_laden: bool,
        mag_ontladen: bool,
        meelezen: bool,
    ) -> int:
        modus = opdracht.modus
        nodig = modus in NOM_MODI
        weg = self._weg(nu, p1, inst)
        self._meld(
            b,
            "p1",
            "⛔ P1-meting ontbreekt of staat stil, nul op de meter gestopt"
            if nodig and weg
            else None,
            "P1-meting is weer bruikbaar" if nodig else None,
        )
        if modus != Modus.HANDMATIG:
            self._handmatig = None
        if nodig:
            if weg:
                b.problemen.append("P1-meting ontbreekt of staat stil")
                b.reden = "geen bruikbare P1-meting"
                self._stop_nom(nu)
                return 0
            return self._nom(
                b,
                nu,
                r,
                p1,
                inst,
                mag_laden and modus != Modus.ALLEEN_ONTLADEN,
                mag_ontladen and modus != Modus.ALLEEN_LADEN,
                meelezen,
                "nul op de meter" if modus == Modus.NOM else f"modus {modus}",
            )
        if modus == Modus.HANDMATIG:
            return self._handmatige_wens(b, nu, opdracht, inst)
        if modus == Modus.STANDBY:
            b.reden = "modus Standby"
            return 0
        b.reden = f"modus {modus}"
        laden = modus == Modus.SNEL_LADEN
        grens = inst.snel_laadvermogen if laden else inst.snel_ontlaadvermogen
        if opdracht.vermogen is not None:
            grens = min(grens, abs(opdracht.vermogen))
        return int(grens) if laden else -int(grens)

    def _handmatige_wens(
        self, b: Besluit, nu: float, opdracht: Opdracht, inst: Instellingen
    ) -> int:
        eigen = opdracht.vermogen is None
        w = inst.handmatig_vermogen if eigen else opdracht.vermogen
        b.reden = "handmatig vermogen"
        if self._handmatig is None or self._handmatig[0] != w:
            self._handmatig = (w, nu)
        duur = inst.handmatig_maximale_duur * 60
        if eigen and w and duur and nu - self._handmatig[1] >= duur:
            b.handmatig_verlopen = True
            b.reden = "maximale duur van handmatig bereikt"
            return 0
        return int(w)

    # ── Nul op de meter ────────────────────────────────────────────────────

    def _stop_nom(self, nu: float) -> None:
        if self._richting:
            self._vorige_richting = self._richting
            self._gestopt = nu
        self._richting = STILSTAND
        self._nom_w = 0
        self._te_laag_sinds = None

    def _te_laag(self, nu: float, doel: float, grens: float, vertraging: float) -> bool:
        """Is het vermogen lang genoeg te laag om te stoppen?"""
        if grens <= 0:
            return doel <= 0
        if doel >= grens:
            self._te_laag_sinds = None
            return False
        if self._te_laag_sinds is None:
            self._te_laag_sinds = nu
        return nu - self._te_laag_sinds >= vertraging

    def _mag_wisselen(self, nu: float, richting: int, inst: Instellingen) -> bool:
        return (
            self._vorige_richting != -richting
            or self._gestopt is None
            or nu - self._gestopt >= inst.wisselvertraging
        )

    def _nom(
        self,
        b: Besluit,
        nu: float,
        r: Rapport,
        p1: Meting,
        inst: Instellingen,
        mag_laden: bool,
        mag_ontladen: bool,
        meelezen: bool,
        reden: str,
    ) -> int:
        b.reden = reden
        if (self._richting == LADEN and not mag_laden) or (
            self._richting == ONTLADEN and not mag_ontladen
        ):
            self._stop_nom(nu)
            return 0
        # Reken alleen met een P1-meting van ná het vorige commando. Anders
        # telt de batterij zijn eigen bijsturing nog een keer mee en loopt het
        # vermogen bij een haperende meter in een paar stappen op naar het max.
        vers = (
            p1.waarde is not None
            and (self._p1_gebruikt is None or p1.tijd > self._p1_gebruikt)
            and (
                self._commando_tijd is None or p1.tijd > self._commando_tijd + INREGELEN
            )
        )
        if not vers:
            return self._nom_w
        self._p1_gebruikt = p1.tijd

        # Wat het huis zou afnemen als de batterij stilstond.
        vraag = p1.waarde - r.vermogen
        ontlaaddoel = vraag + inst.ontlaadmarge
        laaddoel = -vraag - inst.oplaadmarge
        laden_kan = mag_laden and -vraag > inst.laden_starten_bij
        ontladen_kan = mag_ontladen and vraag > inst.ontladen_starten_bij

        if self._richting:
            laden = self._richting == LADEN
            doel = laaddoel if laden else ontlaaddoel
            te_laag = self._te_laag(
                nu,
                doel,
                inst.laden_stoppen_onder if laden else inst.ontladen_stoppen_onder,
                inst.laden_stopvertraging if laden else inst.ontladen_stopvertraging,
            )
            # Op 0 W is hij meteen echt gestopt. Opnieuw beginnen kan dan alleen
            # boven de startgrens, niet met een paar watt.
            niets = int(doel) <= 0
            if niets or te_laag:
                if not niets:
                    b.reden = f"vermogen te laag ({int(doel)} W)"
                elif ontladen_kan if laden else laden_kan:
                    b.reden = "er is vermogen voor de andere richting"
                else:
                    b.reden = "geen overschot" if laden else "geen vraag"
                self._stop_nom(nu)
                return 0
            self._nom_w = self._richting * int(doel)
            return self._nom_w

        if not meelezen and abs(r.vermogen) >= STIL:
            b.reden = "wacht tot de batterij stilstaat"
            return 0
        if ontladen_kan and self._mag_wisselen(nu, ONTLADEN, inst):
            self._richting = ONTLADEN
            self._nom_w = -int(ontlaaddoel * STARTFACTOR)
        elif laden_kan and self._mag_wisselen(nu, LADEN, inst):
            self._richting = LADEN
            self._nom_w = int(laaddoel * STARTFACTOR)
        return self._nom_w

    # ── Beveiligingen ──────────────────────────────────────────────────────

    def _bijlaadwens(
        self,
        b: Besluit,
        r: Rapport,
        w: int,
        modus: Modus,
        inst: Instellingen,
        aan: bool,
    ) -> int:
        if not aan or modus in (Modus.HANDMATIG, Modus.SNEL_LADEN):
            self._bijladen = False
        elif r.soc >= r.min_soc:
            # Precies op het minimum stoppen: daar mag de accu nog niet
            # ontladen, dus laden en ontladen kunnen elkaar niet afwisselen.
            self._bijladen = False
        elif r.soc <= r.min_soc - inst.bijladen_daling:
            self._bijladen = True
        self._meld(
            b,
            "bijladen",
            f"🛟 Accu op {r.soc}%, bijladen tot {r.min_soc}% gestart"
            if self._bijladen
            else None,
            "Bijladen klaar",
        )
        if not self._bijladen or w >= inst.bijlaadvermogen:
            return w
        b.reden = f"bijladen tot het minimum van {r.min_soc}%"
        return int(inst.bijlaadvermogen)

    def _soc_grenzen(
        self, b: Besluit, r: Rapport, w: int, mag_laden: bool, mag_ontladen: bool
    ) -> int:
        vol = w > 0 and not mag_laden
        leeg = w < 0 and not mag_ontladen
        if vol or leeg:
            b.reden = (
                f"accu vol ({r.soc}%, maximum {r.max_soc}%)"
                if vol
                else f"accu leeg ({r.soc}%, minimum {r.min_soc}%)"
            )
            return 0
        return w

    @staticmethod
    def _maximum(r: Rapport, w: int, modus: Modus, inst: Instellingen) -> int:
        if w > 0:
            grens = inst.max_laadvermogen
            if modus == Modus.SNEL_LADEN:
                grens = inst.snel_laadvermogen
            if r.omvormer_max_laden is not None:
                grens = min(grens, r.omvormer_max_laden)
            return int(min(w, grens))
        grens = inst.max_ontlaadvermogen
        if modus == Modus.SNEL_ONTLADEN:
            grens = inst.snel_ontlaadvermogen
        if r.omvormer_max_ontladen is not None:
            grens = min(grens, r.omvormer_max_ontladen)
        return -int(min(-w, grens))

    def _fasegrens(
        self,
        b: Besluit,
        nu: float,
        r: Rapport,
        w: int,
        inst: Instellingen,
        fase: Fase | None,
    ) -> int:
        begrensd = remt = False
        weg = fase is not None and self._weg(nu, fase.stroom, inst)
        nieuw = w
        # Past het volgens de meting echt niet? Wachten op een nieuwe meting en
        # stap voor stap verhogen begrenzen ook, maar dan zit de fase niet vol.
        vol = False
        if fase is not None and w:
            stroom = fase.stroom
            huidig = r.vermogen if w > 0 else -r.vermogen
            vorig = self._laatste_w if _teken(self._laatste_w) == _teken(w) else 0
            if weg:
                ruimte = inst.veilig_vermogen
            elif stroom.waarde is None:
                ruimte = abs(vorig) or inst.veilig_vermogen
                vol = "fase" in self._actief
            else:
                oud = False
                if self._commando_tijd is not None:
                    oud = stroom.tijd <= self._commando_tijd
                    if stroom.tijd <= self._commando_tijd + INREGELEN:
                        # Gemeten terwijl de batterij nog bezig was: ga uit van
                        # het vermogen van toen, anders lijkt er te veel ruimte.
                        toen = _teken(w) * self._vermogen_bij_commando
                        huidig = min(huidig, toen)
                over = inst.max_fasestroom - _teken(w) * stroom.waarde
                ruimte = max(0, huidig + over * fase.spanning)
                vol = ruimte < abs(w) or (oud and "fase" in self._actief)
                if oud:
                    ruimte = min(ruimte, abs(vorig) or inst.veilig_vermogen)
                if self._fase_begrensd and vorig:
                    ruimte = min(ruimte, abs(vorig) + FASE_STIJGING)
            if ruimte < abs(w):
                begrensd = True
                nieuw = _teken(w) * (int(ruimte) // 10 * 10)
                if abs(nieuw) < STIL:
                    nieuw = 0
                gemeten = r.vermogen if w > 0 else -r.vermogen
                marge = FASE_REMT_NOG if "fase" in self._actief else FASE_REMT
                remt = gemeten < STIL or gemeten >= abs(nieuw) - marge
                b.fase_voorzorg = not weg and not remt
                remt = weg or (vol and remt)
                if remt:
                    b.reden += ", begrensd door de fase"
        if weg:
            b.problemen.append("Fasemeting ontbreekt of staat stil")
        self._meld(
            b,
            "faseweg",
            f"⚠️ Fasemeting ontbreekt, hooguit {inst.veilig_vermogen:.0f} W"
            if weg
            else None,
            "Fasemeting is weer bruikbaar" if fase is not None else None,
        )
        self._fase_begrensd = begrensd
        self._meld(
            b,
            "fase",
            f"⚠️ Fase zit vol, vermogen begrensd op {abs(nieuw)} W"
            if remt and not weg
            else None,
            "Weer genoeg ruimte op de fase" if w and not weg else None,
        )
        return nieuw

    # ── Commando ───────────────────────────────────────────────────────────

    @staticmethod
    def _stand(r: Rapport) -> dict[str, int]:
        return {
            "acMode": r.ac_mode,
            "inputLimit": r.input_limit,
            "outputLimit": r.output_limit,
            "smartMode": r.smart_mode,
        }

    def _controleer_vorig_commando(self, b: Besluit, r: Rapport) -> None:
        if self._verwacht is not None:
            stand = self._stand(r)
            if all(stand[k] == v for k, v in self._verwacht.items()):
                self._niet_bevestigd = 0
            else:
                self._niet_bevestigd += 1
        mis = self._niet_bevestigd >= BEVESTIGEN_NA
        if mis:
            b.problemen.append("Batterij voert commando's niet uit")
        self._meld(
            b,
            "bevestiging",
            "⚠️ Batterij voert commando's niet uit. Stuurt er nog iets anders, "
            "zoals een ander pakket of HEMS in de Zendure-app?"
            if mis
            else None,
            "Batterij voert commando's weer uit",
        )

    def _maak_commando(
        self,
        b: Besluit,
        nu: float,
        r: Rapport,
        w: int,
        inst: Instellingen,
        meelezen: bool,
    ) -> None:
        if w:
            self._rust_sinds = self._flash_tijd = None
            doel = {
                "acMode": 1 if w > 0 else 2,
                "inputLimit": max(0, w),
                "outputLimit": max(0, -w),
                "smartMode": 1,
            }
        else:
            if self._rust_sinds is None:
                self._rust_sinds = nu
            in_rust = nu - self._rust_sinds >= inst.standby_vertraging * 60
            al_klaar = r.smart_mode == 0 and not r.input_limit and not r.output_limit
            flash = al_klaar or (in_rust and not r.kalibreren)
            # Het relais blijft staan zoals het staat: dat scheelt schakelen.
            doel = {"inputLimit": 0, "outputLimit": 0, "smartMode": 0 if flash else 1}
        if meelezen:
            return
        stand = self._stand(r)
        if all(stand[k] == v for k, v in doel.items()):
            self._verwacht = doel
            return
        if doel["smartMode"] == 0:
            # Weigert de batterij Flash, probeer het dan hooguit elke minuut.
            if self._flash_tijd is not None and nu - self._flash_tijd < FLASH_WACHT:
                return
            self._flash_tijd = nu
            b.naar_flash = True
            b.gebeurtenissen.append(
                f"💤 {inst.standby_vertraging:.0f} minuten stil, batterij naar Flash"
            )
        b.commando = doel
        self._verwacht = doel
        self._commando_tijd = nu
        self._vermogen_bij_commando = r.vermogen

    @property
    def op_stand(self) -> bool:
        """Staat de batterij zoals bedoeld, zonder dat er iets verstuurd moet?"""
        return self._verwacht is not None

    def commando_mislukt(self) -> None:
        """Het commando is niet aangekomen; de volgende stap probeert opnieuw."""
        self._verwacht = None
