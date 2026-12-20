"""Instellen via het scherm van Home Assistant."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)
import voluptuous as vol

from .api import VerbindingFout, ZendureApi
from .const import (
    CONF_FASE_SPANNING,
    CONF_FASE_STROOM,
    CONF_IP,
    CONF_MAX_FASESTROOM,
    CONF_P1,
    CONF_START_EXPORT,
    CONF_START_IMPORT,
    DOMAIN,
    NAAM,
)


def _sensor(soort: str) -> EntitySelector:
    return EntitySelector(EntitySelectorConfig(domain="sensor", device_class=soort))


BRONNEN = {
    vol.Required(CONF_IP): TextSelector(),
    vol.Required(CONF_P1): _sensor("power"),
    vol.Optional(CONF_FASE_STROOM): _sensor("current"),
    vol.Optional(CONF_FASE_SPANNING): _sensor("voltage"),
}
KWH = NumberSelector(
    NumberSelectorConfig(
        min=0, step="any", unit_of_measurement="kWh", mode=NumberSelectorMode.BOX
    )
)
EERSTE_KEER = {
    vol.Required(CONF_MAX_FASESTROOM, default=16): NumberSelector(
        NumberSelectorConfig(
            min=6,
            max=63,
            step=0.5,
            unit_of_measurement="A",
            mode=NumberSelectorMode.BOX,
        )
    ),
    vol.Optional(CONF_START_IMPORT, default=0): KWH,
    vol.Optional(CONF_START_EXPORT, default=0): KWH,
}


class ZendureConfigFlow(ConfigFlow, domain=DOMAIN):
    """Eén scherm voor de bronnen, ook om ze later te wijzigen."""

    VERSION = 1

    async def _controleer(self, invoer: dict[str, Any]) -> dict[str, str]:
        api = ZendureApi(async_get_clientsession(self.hass), invoer[CONF_IP])
        try:
            rapport, _ = await api.lees()
        except VerbindingFout:
            return {CONF_IP: "niet_bereikbaar"}
        await self.async_set_unique_id(rapport.sn)
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Eerste keer instellen."""
        fouten: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_IP] = user_input[CONF_IP].strip()
            if not (fouten := await self._controleer(user_input)):
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=NAAM, data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(BRONNEN | EERSTE_KEER), user_input
            ),
            errors=fouten,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """IP-adres of sensoren wijzigen."""
        entry = self._get_reconfigure_entry()
        fouten: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_IP] = user_input[CONF_IP].strip()
            if not (fouten := await self._controleer(user_input)):
                self._abort_if_unique_id_mismatch(reason="andere_batterij")
                rest = {
                    k: v
                    for k, v in entry.data.items()
                    if k in (CONF_MAX_FASESTROOM, CONF_START_IMPORT, CONF_START_EXPORT)
                }
                return self.async_update_reload_and_abort(entry, data=rest | user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(BRONNEN), user_input or entry.data
            ),
            errors=fouten,
        )
