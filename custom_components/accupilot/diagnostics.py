"""Gegevens voor foutzoeken, zonder serienummers en adressen."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_IP
from .coordinator import ZendureConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ZendureConfigEntry
) -> dict[str, Any]:
    """Alles wat nodig is om een beslissing na te rekenen."""
    c = entry.runtime_data
    return {
        "configuratie": async_redact_data(dict(entry.data), {CONF_IP}),
        "rapport": async_redact_data(c.ruw, {"sn"}),
        "instellingen": asdict(c.inst),
        "tellers": c.tellers.als_dict(),
        "modus": c.modus,
        "sturing": c.sturing,
        "bijladen": c.bijladen,
        "besluit": asdict(c.data.besluit),
        "regeldetails": list(c.details),
    }
