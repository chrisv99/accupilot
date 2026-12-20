"""Nagebootst huis met een batterij die commando's uitvoert."""

from custom_components.zendure_integratie.kern.model import (
    Besluit,
    Fase,
    Instellingen,
    Meting,
    Modus,
    Opdracht,
    Rapport,
)
from custom_components.zendure_integratie.kern.regelaar import Regelaar
from tests.rapporten import rapport_json


class Huis:
    """Elke stap: meten, beslissen en het commando uitvoeren.

    `vraag` is het verbruik min de zon. `p1_levend` en `fase_levend` bevriezen
    de meter, `luistert` laat de batterij commando's negeren.
    """

    def __init__(self, modus=Modus.NOM, vraag=0, soc=50, **inst):
        self.regelaar = Regelaar()
        self.modus = modus
        self.opdracht_vermogen = None
        self.vraag = vraag
        self.velden = {"electricLevel": soc}
        self.inst = Instellingen(
            **{"max_laadvermogen": 4000, "max_ontlaadvermogen": 4000, **inst}
        )
        self.nu = 1_000_000.0
        self.p1_levend = self.fase_levend = self.luistert = True
        self.p1 = Meting()
        self.fase_rest = None  # W op de fase zonder batterij; None = niet ingesteld
        self.fase = None
        self.fase_traag = False  # meet vlak ná een commando nog het oude vermogen
        self.vorig_vermogen = 0
        self.bijladen = False
        self.meelezen = False
        self.vast_vermogen = None  # vermogen dat iets anders instelt
        self.commandos: list[dict[str, int]] = []
        self.log: list[str] = []
        self.flash = 0

    @property
    def vermogen(self) -> int:
        """Wat de batterij werkelijk doet."""
        if self.vast_vermogen is not None:
            return self.vast_vermogen
        if self.velden.get("acMode", 2) == 1:
            return self.velden.get("inputLimit", 0)
        return -self.velden.get("outputLimit", 0)

    def rapport(self) -> Rapport:
        w = self.vermogen
        return Rapport.van_json(
            rapport_json(
                **{
                    "outputPackPower": max(0, w),
                    "gridInputPower": max(0, w),
                    "packInputPower": max(0, -w),
                    "outputHomePower": max(0, -w),
                    **self.velden,
                }
            )
        )

    def stap(self, seconden=5.0) -> Besluit:
        self.nu += seconden
        if self.p1_levend:
            self.p1 = Meting(self.vraag + self.vermogen, self.nu - 0.5)
        if self.fase_rest is not None and (self.fase_levend or self.fase is None):
            vermogen = self.vorig_vermogen if self.fase_traag else self.vermogen
            tijd = self.nu - (4 if self.fase_traag else 0.5)
            self.fase = Fase(Meting((self.fase_rest + vermogen) / 230, tijd), 230)
        self.vorig_vermogen = self.vermogen
        b = self.regelaar.stap(
            self.nu,
            self.rapport(),
            self.p1,
            Opdracht(self.modus, self.opdracht_vermogen),
            self.inst,
            fase=self.fase,
            bijladen_aan=self.bijladen,
            meelezen=self.meelezen,
        )
        self.log += b.gebeurtenissen
        self.flash += b.naar_flash
        if b.commando:
            self.commandos.append(b.commando)
            if self.luistert:
                self.velden.update(b.commando)
        return b

    def stappen(self, aantal: int, seconden=5.0) -> Besluit:
        for _ in range(aantal):
            b = self.stap(seconden)
        return b
