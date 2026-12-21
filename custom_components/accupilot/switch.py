"""Schakelaars."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ZendureConfigEntry
from .entity import ZendureEntity

STURING = SwitchEntityDescription(key="sturing", name="Sturing", icon="mdi:steering")
BIJLADEN = SwitchEntityDescription(
    key="bijladen",
    name="Bijladen onder minimum",
    icon="mdi:lifebuoy",
    entity_category=EntityCategory.CONFIG,
)
UITGEBREIDE_LOG = SwitchEntityDescription(
    key="uitgebreide_log",
    name="Uitgebreide log",
    icon="mdi:text-box-multiple-outline",
    entity_category=EntityCategory.CONFIG,
)
EXTERNE_OPDRACHTEN = SwitchEntityDescription(
    key="externe_opdrachten",
    name="Externe opdrachten",
    icon="mdi:clipboard-check-outline",
)
TERUGLEVERING = SwitchEntityDescription(
    key="pv_teruglevering",
    name="PV-teruglevering toestaan",
    icon="mdi:solar-power",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZendureConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Maak de schakelaars."""
    c = entry.runtime_data
    lijst: list[SwitchEntity] = [
        Sturing(c, "switch", STURING),
        Bijladen(c, "switch", BIJLADEN),
        UitgebreideLog(c, "switch", UITGEBREIDE_LOG),
        ExterneOpdrachten(c, "switch", EXTERNE_OPDRACHTEN),
    ]
    if c.data.rapport.teruglevering is not None:
        lijst.append(Teruglevering(c, "switch", TERUGLEVERING))
    async_add_entities(lijst)


class Sturing(ZendureEntity, SwitchEntity):
    """Uit = alleen meelezen; de integratie verandert dan niets."""

    @property
    def is_on(self) -> bool:
        return self.coordinator.sturing

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_sturing(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_sturing(False)


class Bijladen(ZendureEntity, SwitchEntity):
    """Bijladen als de accu te ver onder het minimum zakt."""

    @property
    def is_on(self) -> bool:
        return self.coordinator.bijladen

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_bijladen(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_bijladen(False)


class UitgebreideLog(ZendureEntity, SwitchEntity):
    """Ook elke bijstelling van het vermogen in de log."""

    @property
    def is_on(self) -> bool:
        return self.coordinator.uitgebreide_log

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_uitgebreide_log(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_uitgebreide_log(False)


class ExterneOpdrachten(ZendureEntity, SwitchEntity):
    """Uit = opdrachten van een strategie of automatisering negeren."""

    @property
    def is_on(self) -> bool:
        return self.coordinator.externe_opdrachten

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_externe_opdrachten(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_externe_opdrachten(False)


class Teruglevering(ZendureEntity, SwitchEntity):
    """Mag zonnestroom van de PV-poort naar het net?"""

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.rapport.teruglevering == 1

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_apparaat(
            "gridReverse", 1, "PV-teruglevering toegestaan"
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_zet_apparaat(
            "gridReverse", 2, "PV-teruglevering verboden"
        )
