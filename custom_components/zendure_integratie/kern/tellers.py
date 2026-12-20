"""Tellers: energie, rendement, relais en Flash."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any

from .model import Rapport

MAX_GAT = 60  # s; over een langere onderbreking wordt niet geschat
BAK = 300  # s per tijdvak voor het rendement over 24 uur
DAG = 86400
MIN_ENERGIE = 0.1  # kWh; met minder zegt een rendement niets


@dataclass
class Tellers:
    """Standen die een herstart overleven. Energie in kWh."""

    energie_import: float = 0.0
    energie_export: float = 0.0
    energie_pv: float = 0.0
    import_vandaag: float = 0.0
    export_vandaag: float = 0.0
    pv_vandaag: float = 0.0
    nul_import_vandaag: float = 0.0  # seconden
    relais_vandaag: int = 0
    flash_totaal: int = 0
    laatste_kalibratie: float | None = None
    dag: str | None = None
    # Per tijdvak: [begin, laden AC, laden DC, ontladen AC, ontladen DC]
    bakken: list[list[float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._vorig: tuple[float, Rapport] | None = None

    @classmethod
    def van_dict(cls, data: dict[str, Any] | None) -> Tellers:
        """Lees opgeslagen standen; onbekende velden worden overgeslagen."""
        bekend = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in (data or {}).items() if k in bekend})

    def als_dict(self) -> dict[str, Any]:
        """Standen om op te slaan."""
        return asdict(self)

    def bijwerken(
        self, nu: float, dag: str, r: Rapport, nul_import: bool = False
    ) -> None:
        """Tel de energie sinds de vorige meting erbij op."""
        if self.dag != dag:
            self.dag = dag
            self.import_vandaag = self.export_vandaag = self.pv_vandaag = 0.0
            self.nul_import_vandaag = 0.0
            self.relais_vandaag = 0
        # Na een herstart is niet bekend of de accu net vol is of al langer.
        net_vol = self._vorig is not None and self._vorig[1].soc != 100
        if r.soc == 100 and (net_vol or self.laatste_kalibratie is None):
            self.laatste_kalibratie = nu
        vorig, self._vorig = self._vorig, (nu, r)
        if vorig is None:
            return
        duur, v = nu - vorig[0], vorig[1]
        if v.ac_mode != r.ac_mode:
            self.relais_vandaag += 1
        if not 0 < duur <= MAX_GAT:
            return

        def kwh(a: float, b: float) -> float:
            return max(0.0, (a + b) / 2 * duur / 3_600_000)

        laden, ontladen = kwh(v.naar_pack, r.naar_pack), kwh(v.uit_pack, r.uit_pack)
        pv = kwh(v.pv, r.pv)
        self.energie_import += laden
        self.energie_export += ontladen
        self.energie_pv += pv
        self.import_vandaag += laden
        self.export_vandaag += ontladen
        self.pv_vandaag += pv
        if nul_import:
            self.nul_import_vandaag += duur

        begin = nu // BAK * BAK
        if not self.bakken or self.bakken[-1][0] != begin:
            self.bakken.append([begin, 0.0, 0.0, 0.0, 0.0])
            self.bakken = [bak for bak in self.bakken if bak[0] > nu - DAG]
        bak = self.bakken[-1]
        bak[1] += laden
        bak[2] += kwh(v.laden_dc, r.laden_dc)
        bak[3] += ontladen
        bak[4] += kwh(v.ontladen_dc, r.ontladen_dc)

    def _som(self, kolom: int) -> float:
        return sum(bak[kolom] for bak in self.bakken)

    @property
    def rte(self) -> float | None:
        """Rendement van heen en terug, over alles wat geteld is."""
        if self.energie_import < MIN_ENERGIE:
            return None
        rte = self.energie_export / self.energie_import * 100
        return round(rte, 2) if rte <= 100 else None

    @property
    def rendement_laden(self) -> float | None:
        """Rendement van laden over de laatste 24 uur."""
        ac, dc = self._som(1), self._som(2)
        return round(min(100.0, dc / ac * 100), 1) if ac >= MIN_ENERGIE else None

    @property
    def rendement_ontladen(self) -> float | None:
        """Rendement van ontladen over de laatste 24 uur."""
        ac, dc = self._som(3), self._som(4)
        return round(min(100.0, ac / dc * 100), 1) if dc >= MIN_ENERGIE else None

    def _effectief(self, gemeten: float | None) -> float:
        """Gemeten rendement, anders afgeleid van heen en terug, anders 95%."""
        if gemeten is not None and gemeten >= 70:
            return gemeten / 100
        rte = self.rte
        return (rte / 100) ** 0.5 if rte and rte >= 50 else 0.95

    def beschikbaar(self, r: Rapport) -> float | None:
        """Energie die het huis nog uit de accu kan halen."""
        if r.pack.capaciteit is None:
            return None
        deel = max(0, min(r.soc, r.max_soc) - r.min_soc) / 100
        rendement = self._effectief(self.rendement_ontladen)
        return round(deel * r.pack.capaciteit * rendement, 2)

    def benodigd(self, r: Rapport) -> float | None:
        """Energie die nodig is om de accu tot het maximum te laden."""
        if r.pack.capaciteit is None:
            return None
        deel = max(0, r.max_soc - r.soc) / 100
        return round(
            deel * r.pack.capaciteit / self._effectief(self.rendement_laden), 2
        )
