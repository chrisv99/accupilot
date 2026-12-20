"""Aan/uit-sensoren."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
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
    """Maak de aan/uit-sensoren."""
    c = entry.runtime_data
    async_add_entities(
        [
            Probleem(
                c,
                "binary_sensor",
                BinarySensorEntityDescription(
                    key="probleem",
                    name="Probleem",
                    device_class=BinarySensorDeviceClass.PROBLEM,
                    entity_category=EntityCategory.DIAGNOSTIC,
                ),
            ),
            NulImport(
                c,
                "binary_sensor",
                BinarySensorEntityDescription(
                    key="nul_import", name="Nul import", icon="mdi:leaf"
                ),
            ),
        ]
    )


class Probleem(ZendureEntity, BinarySensorEntity):
    """Aan zodra de regeling iets niet kan of de batterij een fout meldt."""

    @property
    def _problemen(self) -> list[str]:
        if not self.coordinator.last_update_success:
            return ["Batterij niet bereikbaar"]
        data = self.coordinator.data
        extra = ["Batterij meldt een fout, zie de Zendure-app"] * bool(
            data.rapport.fout
        )
        return data.besluit.problemen + extra

    @property
    def available(self) -> bool:
        """Juist zonder verbinding moet deze sensor iets zeggen."""
        return True

    @property
    def is_on(self) -> bool:
        return bool(self._problemen)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"problemen": self._problemen}


class NulImport(ZendureEntity, BinarySensorEntity):
    """Aan als het huis nu niets van het net afneemt."""

    @property
    def is_on(self) -> bool | None:
        p1 = self.coordinator.data.p1
        return None if p1 is None else p1 < 1
