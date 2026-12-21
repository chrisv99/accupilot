"""Instellingen met een getal."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfPower,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ZendureConfigEntry
from .entity import ZendureEntity
from .kern.model import Rapport

MAX_W = 12000


def _getal(
    key: str,
    name: str,
    icon: str,
    laag: float,
    hoog: float,
    eenheid: str,
    stap: float = 1,
) -> NumberEntityDescription:
    return NumberEntityDescription(
        key=key,
        name=name,
        icon=icon,
        native_min_value=laag,
        native_max_value=hoog,
        native_step=stap,
        native_unit_of_measurement=eenheid,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
    )


W, SEC, MIN = UnitOfPower.WATT, UnitOfTime.SECONDS, UnitOfTime.MINUTES
OP, AF = "mdi:battery-arrow-down", "mdi:battery-arrow-up"
KLOK = "mdi:timer-outline"

# De sleutel is de naam van het veld in Instellingen.
INSTELLINGEN = (
    _getal("max_laadvermogen", "Maximaal laadvermogen", OP, 0, MAX_W, W),
    _getal("max_ontlaadvermogen", "Maximaal ontlaadvermogen", AF, 0, MAX_W, W),
    _getal("snel_laadvermogen", "Snel laden vermogen", OP, 0, MAX_W, W),
    _getal("snel_ontlaadvermogen", "Snel ontladen vermogen", AF, 0, MAX_W, W),
    _getal("laden_starten_bij", "Laden starten bij teruglevering", OP, 30, 2000, W),
    _getal("laden_stoppen_onder", "Laden stoppen onder", OP, 0, 1500, W),
    _getal("laden_stopvertraging", "Laden stopvertraging", KLOK, 0, 900, SEC),
    _getal("ontladen_starten_bij", "Ontladen starten bij verbruik", AF, 30, 2000, W),
    _getal("ontladen_stoppen_onder", "Ontladen stoppen onder", AF, 0, 1500, W),
    _getal("ontladen_stopvertraging", "Ontladen stopvertraging", KLOK, 0, 900, SEC),
    _getal("oplaadmarge", "Oplaadmarge", OP, 0, 250, W),
    _getal("ontlaadmarge", "Ontlaadmarge", AF, 0, 250, W),
    _getal("wisselvertraging", "Wisselvertraging", KLOK, 0, 900, SEC),
    _getal("standby_vertraging", "Wachttijd naar Flash", KLOK, 5, 120, MIN),
    _getal("handmatig_maximale_duur", "Handmatig maximale duur", KLOK, 0, 1440, MIN),
    _getal("bijladen_daling", "Bijladen na daling", "mdi:lifebuoy", 1, 10, PERCENTAGE),
    _getal("bijlaadvermogen", "Bijlaadvermogen", "mdi:lifebuoy", 100, 4000, W),
    _getal(
        "max_fasestroom",
        "Maximale fasestroom",
        "mdi:current-ac",
        6,
        63,
        UnitOfElectricCurrent.AMPERE,
        0.5,
    ),
    _getal("veilig_vermogen", "Veilig vermogen", "mdi:shield-check", 0, 4000, W),
    _getal("p1_wachttijd", "P1-wachttijd", KLOK, 15, 300, SEC),
    _getal("regelinterval", "Regelinterval", KLOK, 3, 30, SEC),
)
HANDMATIG = NumberEntityDescription(
    key="handmatig_vermogen",
    name="Handmatig vermogen",
    icon="mdi:hand-back-right",
    native_step=10,
    native_unit_of_measurement=W,
    mode=NumberMode.SLIDER,
)


@dataclass(frozen=True)
class Apparaat:
    """Instelling die in de batterij zelf staat."""

    beschrijving: NumberEntityDescription
    veld: str
    lees: Callable[[Rapport], int | None]
    factor: int = 1


APPARAAT = (
    Apparaat(
        _getal(
            "minimaal_laadpercentage",
            "Minimaal laadpercentage",
            "mdi:battery-low",
            0,
            50,
            PERCENTAGE,
        ),
        "minSoc",
        lambda r: r.min_soc,
        10,
    ),
    Apparaat(
        _getal(
            "maximaal_laadpercentage",
            "Maximaal laadpercentage",
            "mdi:battery-high",
            70,
            100,
            PERCENTAGE,
        ),
        "socSet",
        lambda r: r.max_soc,
        10,
    ),
    Apparaat(
        _getal("omvormer_max_laden", "Omvormer maximaal laden", OP, 100, MAX_W, W),
        "chargeMaxLimit",
        lambda r: r.omvormer_max_laden,
    ),
    Apparaat(
        _getal(
            "omvormer_max_ontladen", "Omvormer maximaal ontladen", AF, 100, MAX_W, W
        ),
        "inverseMaxPower",
        lambda r: r.omvormer_max_ontladen,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZendureConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Maak de instellingen."""
    c = entry.runtime_data
    async_add_entities(
        [Instelling(c, "number", d) for d in INSTELLINGEN]
        + [HandmatigVermogen(c, "number", HANDMATIG)]
        + [
            ApparaatInstelling(c, a)
            for a in APPARAAT
            if a.lees(c.data.rapport) is not None
        ]
    )


class Instelling(ZendureEntity, NumberEntity):
    """Instelling van de integratie."""

    @property
    def native_value(self) -> float:
        return getattr(self.coordinator.inst, self.entity_description.key)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_zet_instelling(self.entity_description.key, value)


class HandmatigVermogen(Instelling):
    """Vermogen in de modus Handmatig: positief laden, negatief ontladen."""

    @property
    def native_max_value(self) -> float:
        return self.coordinator.inst.max_laadvermogen

    @property
    def native_min_value(self) -> float:
        return -self.coordinator.inst.max_ontlaadvermogen


class ApparaatInstelling(ZendureEntity, NumberEntity):
    """Instelling in de batterij zelf, met de stand die de batterij meldt."""

    def __init__(self, coordinator, apparaat: Apparaat) -> None:
        super().__init__(coordinator, "number", apparaat.beschrijving)
        self._apparaat = apparaat

    @property
    def native_value(self) -> float | None:
        return self._apparaat.lees(self.coordinator.data.rapport)

    async def async_set_native_value(self, value: float) -> None:
        a = self._apparaat
        eenheid = self.entity_description.native_unit_of_measurement
        await self.coordinator.async_zet_apparaat(
            a.veld,
            int(value * a.factor),
            f"{self.entity_description.name}: {value:.0f} {eenheid}",
        )
