"""Gemeenschappelijke basis van alle entiteiten."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAAM
from .coordinator import ZendureCoordinator


class ZendureEntity(CoordinatorEntity[ZendureCoordinator]):
    """Entiteit met een vaste naam: <soort>.zendure_integratie_<sleutel>."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        platform: str,
        beschrijving: EntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = beschrijving
        self._attr_unique_id = f"{DOMAIN}_{beschrijving.key}"
        self.entity_id = f"{platform}.{DOMAIN}_{beschrijving.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, DOMAIN)},
            name=NAAM,
            manufacturer="Zendure",
            model=coordinator.data.rapport.product,
        )
