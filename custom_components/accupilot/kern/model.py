"""Gegevens waarmee de rekenkern werkt.

Afspraak over het teken: vermogen is positief bij laden en negatief bij
ontladen. P1-vermogen is positief bij afname en negatief bij teruglevering.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Modus(StrEnum):
    """Wat de batterij moet doen."""

    STANDBY = "Standby"
    HANDMATIG = "Handmatig"
    NOM = "Nul op de meter"
    ALLEEN_LADEN = "Alleen laden"
    ALLEEN_ONTLADEN = "Alleen ontladen"
    SNEL_LADEN = "Snel laden"
    SNEL_ONTLADEN = "Snel ontladen"


NOM_MODI = (Modus.NOM, Modus.ALLEEN_LADEN, Modus.ALLEEN_ONTLADEN)


class RapportFout(ValueError):
    """Het rapport van de batterij is onvolledig of onleesbaar."""


# Capaciteit in kWh per packType.
CAPACITEIT = {
    5: 2.88,
    70: 1.92,
    240: 1.92,
    250: 0.96,
    280: 2.88,
    300: 1.92,
    350: 2.88,
    500: 2.40,
}
# Deze omvormers hebben onder packType 70 een accu van 8 kWh.
CAPACITEIT_MIX = {**CAPACITEIT, 70: 8.00}

_VERPLICHT = (
    "electricLevel",
    "acMode",
    "inputLimit",
    "outputLimit",
    "smartMode",
    "minSoc",
    "socSet",
    "outputPackPower",
    "packInputPower",
    "gridInputPower",
    "outputHomePower",
)


def _graden(waarde: Any) -> float | None:
    return None if waarde is None else round((float(waarde) - 2731) / 10, 1)


@dataclass(frozen=True)
class Pack:
    """De accu onder de omvormer."""

    sn: str = ""
    type: int = 0
    soc: int | None = None
    richting: int = 0
    vermogen: int = 0
    temperatuur: float | None = None
    max_cel: int | None = None
    min_cel: int | None = None
    capaciteit: float | None = None


@dataclass(frozen=True)
class Rapport:
    """Eén meting van de batterij, uit /properties/report."""

    sn: str
    product: str
    soc: int
    ac_mode: int
    input_limit: int
    output_limit: int
    smart_mode: int
    min_soc: int
    max_soc: int
    naar_pack: int
    uit_pack: int
    van_net: int
    naar_huis: int
    noodstroom_vermogen: int = 0
    noodstroom_modus: int | None = None
    pv: int = 0
    pv_actief: bool = False
    doorvoer: int = 0
    soc_limiet: int = 0
    kalibreren: bool = False
    teruglevering: int | None = None
    omvormer_max_laden: int | None = None
    omvormer_max_ontladen: int | None = None
    omvormer_temperatuur: float | None = None
    spanning: float | None = None
    rssi: int | None = None
    fout: int = 0
    pack: Pack = field(default_factory=Pack)

    @classmethod
    def van_json(cls, data: Any) -> Rapport:
        """Lees het antwoord van de batterij."""
        if not isinstance(data, dict) or not isinstance(data.get("properties"), dict):
            raise RapportFout("geen properties in het rapport")
        p = data["properties"]
        if ontbreekt := [k for k in _VERPLICHT if p.get(k) is None]:
            raise RapportFout(f"ontbrekende velden: {', '.join(ontbreekt)}")
        if not data.get("sn"):
            raise RapportFout("geen serienummer in het rapport")
        try:
            return cls._lees(data, p)
        except (TypeError, ValueError, AttributeError) as fout:
            raise RapportFout(f"onleesbaar rapport: {fout}") from fout

    @classmethod
    def _lees(cls, data: dict[str, Any], p: dict[str, Any]) -> Rapport:
        product = str(data.get("product", ""))
        noodstroom = int(p.get("gridOffPower") or 0)
        zon = int(p.get("solarInputPower") or 0)

        def opt(sleutel: str) -> int | None:
            return None if p.get(sleutel) is None else int(p[sleutel])

        pack = Pack()
        if packs := data.get("packData"):
            a = packs[0]
            soort = int(a.get("packType") or 0)
            tabel = (
                CAPACITEIT_MIX
                if product.startswith(("solarFlow4000Mix", "solarFlow3000Mix"))
                else CAPACITEIT
            )
            # batRateEngkWh bestaat alleen in nieuwere firmware.
            capaciteit = a.get("batRateEngkWh") or tabel.get(soort)
            pack = Pack(
                sn=str(a.get("sn", "")),
                type=soort,
                soc=a.get("socLevel"),
                richting=int(a.get("state") or 0),
                vermogen=int(a.get("power") or 0),
                temperatuur=_graden(a.get("maxTemp")),
                max_cel=a.get("maxVol"),
                min_cel=a.get("minVol"),
                capaciteit=None if capaciteit is None else float(capaciteit),
            )
        return cls(
            sn=str(data["sn"]),
            product=product,
            soc=int(p["electricLevel"]),
            ac_mode=int(p["acMode"]),
            input_limit=int(p["inputLimit"]),
            output_limit=int(p["outputLimit"]),
            smart_mode=int(p["smartMode"]),
            min_soc=int(p["minSoc"]) // 10,
            max_soc=int(p["socSet"]) // 10,
            naar_pack=int(p["outputPackPower"]),
            uit_pack=int(p["packInputPower"]),
            van_net=int(p["gridInputPower"]),
            naar_huis=int(p["outputHomePower"]),
            noodstroom_vermogen=noodstroom,
            noodstroom_modus=opt("gridOffMode"),
            pv=zon + max(0, -noodstroom),
            pv_actief=bool(
                int(p.get("pvStatus") or 0) == 1 or zon > 0 or noodstroom < 0
            ),
            doorvoer=int(p.get("pass") or 0),
            # 16 en hoger betekenen hetzelfde als 0, 1 en 2.
            soc_limiet=int(p.get("socLimit") or 0) % 16,
            kalibreren=int(p.get("socStatus") or 0) == 1,
            teruglevering=opt("gridReverse"),
            omvormer_max_laden=opt("chargeMaxLimit"),
            omvormer_max_ontladen=opt("inverseMaxPower"),
            omvormer_temperatuur=_graden(p.get("hyperTmp")),
            spanning=None if p.get("BatVolt") is None else int(p["BatVolt"]) / 100,
            rssi=opt("rssi"),
            fout=int(p.get("is_error") or 0),
            pack=pack,
        )

    @property
    def vermogen(self) -> int:
        """Vermogen van de batterij aan de kant van het huis."""
        if self.pv_actief or self.noodstroom_vermogen:
            # Zonnestroom en noodstroom lopen buiten de P1 om en mogen de
            # regeling niet in de war brengen: kijk dan alleen naar het net.
            return self.van_net - self.naar_huis
        return self.naar_pack or -self.uit_pack

    @property
    def laden_dc(self) -> int:
        """Vermogen dat werkelijk de accu in gaat."""
        return self.pack.vermogen if self.pack.richting == 1 else 0

    @property
    def ontladen_dc(self) -> int:
        """Vermogen dat werkelijk uit de accu komt."""
        return self.pack.vermogen if self.pack.richting == 2 else 0


@dataclass
class Instellingen:
    """Alles wat achteraf is aan te passen. Vermogen in W, tijd in s of min."""

    max_laadvermogen: float = 2400
    max_ontlaadvermogen: float = 2400
    snel_laadvermogen: float = 2400
    snel_ontlaadvermogen: float = 2400
    laden_starten_bij: float = 400
    laden_stoppen_onder: float = 200
    laden_stopvertraging: float = 60
    ontladen_starten_bij: float = 150
    ontladen_stoppen_onder: float = 100
    ontladen_stopvertraging: float = 60
    oplaadmarge: float = 50
    ontlaadmarge: float = 5
    wisselvertraging: float = 60
    standby_vertraging: float = 15
    handmatig_vermogen: float = 0
    handmatig_maximale_duur: float = 0
    bijladen_daling: float = 3  # % onder het minimale laadpercentage
    bijlaadvermogen: float = 1000
    max_fasestroom: float = 16
    veilig_vermogen: float = 1000
    p1_wachttijd: float = 60
    regelinterval: float = 5

    def controleer(self) -> str | None:
        """Geef een uitleg als twee instellingen elkaar tegenspreken."""
        if self.laden_stoppen_onder and (
            self.laden_stoppen_onder >= self.laden_starten_bij - self.oplaadmarge
        ):
            return (
                "'Laden stoppen onder' moet lager zijn dan 'Laden starten bij' min "
                "de oplaadmarge, anders gaat de batterij pendelen."
            )
        if self.ontladen_stoppen_onder and (
            self.ontladen_stoppen_onder >= self.ontladen_starten_bij
        ):
            return (
                "'Ontladen stoppen onder' moet lager zijn dan 'Ontladen starten "
                "bij', anders gaat de batterij pendelen."
            )
        return None


@dataclass(frozen=True)
class Meting:
    """Een waarde uit Home Assistant, met het moment waarop die binnenkwam.

    `waarde` is None als de sensor nu niets geeft; `tijd` is dan het laatste
    moment waarop hij wel iets gaf (None = nog nooit).
    """

    waarde: float | None = None
    tijd: float | None = None


@dataclass(frozen=True)
class Fase:
    """Meting van de fase waar de batterij op zit; stroom met teken."""

    stroom: Meting
    spanning: float = 230


@dataclass(frozen=True)
class Opdracht:
    """Wat er nu gevraagd wordt. `vermogen` vervangt zo nodig de instelling."""

    modus: Modus
    vermogen: float | None = None


@dataclass
class Besluit:
    """Uitkomst van één regelstap."""

    vermogen: int = 0
    reden: str = ""
    commando: dict[str, int] | None = None
    naar_flash: bool = False
    gebeurtenissen: list[str] = field(default_factory=list)
    problemen: list[str] = field(default_factory=list)
    handmatig_verlopen: bool = False
    # De fase begrenst alleen het commando; de batterij doet zelf al minder.
    fase_voorzorg: bool = False
