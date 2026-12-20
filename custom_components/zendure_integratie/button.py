"""Knoppen."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ZendureConfigEntry
from .entity import ZendureEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZendureConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Maak de knop."""
    async_add_entities(
        [
            Standaardwaarden(
                entry.runtime_data,
                "button",
                ButtonEntityDescription(
                    key="standaardwaarden",
                    name="Standaardwaarden terugzetten",
                    icon="mdi:restore",
                    entity_category=EntityCategory.CONFIG,
                ),
            )
        ]
    )


class Standaardwaarden(ZendureEntity, ButtonEntity):
    """Zet alle regelinstellingen terug, behalve de maximale fasestroom."""

    async def async_press(self) -> None:
        await self.coordinator.async_standaardwaarden()
