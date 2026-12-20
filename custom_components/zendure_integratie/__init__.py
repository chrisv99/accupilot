"""Zendure Integratie: lokale aansturing van een Zendure-thuisbatterij."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import (
    Event,
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType
import voluptuous as vol

from .const import DOMAIN, PLATFORMS
from .coordinator import ZendureConfigEntry, ZendureCoordinator
from .kern.model import Modus, Opdracht

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Entiteiten uit een eerdere versie die niet meer bestaan.
VERVALLEN = (
    ("binary_sensor", "nul_import"),
    ("sensor", "nul_import_vandaag"),
    ("sensor", "vermogen_import"),
    ("sensor", "vermogen_export"),
)

KWH = vol.All(vol.Coerce(float), vol.Range(min=0))
OPDRACHT = vol.Schema(
    {
        vol.Required("modus"): vol.In([m.value for m in Modus]),
        vol.Optional("vermogen"): vol.All(
            vol.Coerce(float), vol.Range(min=-12000, max=12000)
        ),
        vol.Required("duur"): vol.All(vol.Coerce(float), vol.Range(min=1, max=1440)),
        vol.Optional("reden", default=""): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registreer de acties."""

    def coordinator() -> ZendureCoordinator:
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state is ConfigEntryState.LOADED:
                return entry.runtime_data
        raise ServiceValidationError("Zendure Integratie is niet geladen")

    async def geef_opdracht(call: ServiceCall) -> None:
        modus = Modus(call.data["modus"])
        vermogen = call.data.get("vermogen")
        if modus == Modus.HANDMATIG and vermogen is None:
            raise ServiceValidationError("Geef bij Handmatig ook het vermogen op")
        await coordinator().async_geef_opdracht(
            Opdracht(modus, vermogen),
            timedelta(minutes=call.data["duur"]),
            call.data["reden"],
        )

    async def stop_opdracht(call: ServiceCall) -> None:
        await coordinator().async_stop_opdracht()

    async def zet_tellers(call: ServiceCall) -> None:
        await coordinator().async_zet_tellers(
            call.data.get("energie_import"), call.data.get("energie_export")
        )

    async def regeldetails(call: ServiceCall) -> ServiceResponse:
        namen = ("tijd", "p1", "batterij", "soc", "nieuw_vermogen", "reden")
        rijen: list[Any] = list(coordinator().details)[-call.data["aantal"] :]
        return {"regels": [dict(zip(namen, r, strict=True)) for r in rijen]}

    hass.services.async_register(DOMAIN, "geef_opdracht", geef_opdracht, OPDRACHT)
    hass.services.async_register(DOMAIN, "stop_opdracht", stop_opdracht, vol.Schema({}))
    hass.services.async_register(
        DOMAIN,
        "zet_tellers",
        zet_tellers,
        vol.All(
            vol.Schema(
                {
                    vol.Optional("energie_import"): KWH,
                    vol.Optional("energie_export"): KWH,
                }
            ),
            cv.has_at_least_one_key("energie_import", "energie_export"),
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "regeldetails",
        regeldetails,
        vol.Schema(
            {
                vol.Optional("aantal", default=100): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=5000)
                )
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ZendureConfigEntry) -> bool:
    """Start de integratie."""
    register = er.async_get(hass)
    for platform, sleutel in VERVALLEN:
        if oud := register.async_get_entity_id(platform, DOMAIN, f"{DOMAIN}_{sleutel}"):
            register.async_remove(oud)
    coordinator = ZendureCoordinator(hass, entry)
    await coordinator.async_laden()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    async def stoppen(event: Event) -> None:
        await coordinator.async_shutdown()
        await coordinator.async_afsluiten()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stoppen))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZendureConfigEntry) -> bool:
    """Stop de integratie en laat de batterij stilstaan."""
    if gelukt := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_shutdown()
        await entry.runtime_data.async_afsluiten()
    return gelukt
