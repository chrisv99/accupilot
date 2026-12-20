"""Keuzelijsten: modus en noodstroom."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ZendureConfigEntry, ZendureCoordinator
from .entity import ZendureEntity
from .kern.model import Modus

NOODSTROOM = {0: "Normaal", 1: "Eco", 2: "Uit"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZendureConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Maak de keuzelijsten."""
    c = entry.runtime_data
    lijst: list[SelectEntity] = [ModusKeuze(c)]
    if c.data.rapport.noodstroom_modus is not None:
        lijst.append(NoodstroomKeuze(c))
    async_add_entities(lijst)


class ModusKeuze(ZendureEntity, SelectEntity):
    """De modus die de gebruiker kiest."""

    _attr_options = [m.value for m in Modus]

    def __init__(self, coordinator: ZendureCoordinator) -> None:
        super().__init__(
            coordinator,
            "select",
            SelectEntityDescription(key="modus", name="Modus", icon="mdi:tune-variant"),
        )

    @property
    def current_option(self) -> str:
        return self.coordinator.modus.value

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_zet_modus(Modus(option))


class NoodstroomKeuze(ZendureEntity, SelectEntity):
    """Stand van de noodstroomuitgang."""

    _attr_options = list(NOODSTROOM.values())

    def __init__(self, coordinator: ZendureCoordinator) -> None:
        super().__init__(
            coordinator,
            "select",
            SelectEntityDescription(
                key="noodstroom",
                name="Noodstroom",
                icon="mdi:power-plug",
                entity_category=EntityCategory.CONFIG,
            ),
        )

    @property
    def current_option(self) -> str | None:
        return NOODSTROOM.get(self.coordinator.data.rapport.noodstroom_modus)

    async def async_select_option(self, option: str) -> None:
        waarde = next(k for k, v in NOODSTROOM.items() if v == option)
        await self.coordinator.async_zet_apparaat(
            "gridOffMode", waarde, f"Noodstroom: {option}"
        )
