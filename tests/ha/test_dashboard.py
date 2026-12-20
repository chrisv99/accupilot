"""Het dashboard mag alleen entiteiten gebruiken die echt bestaan."""

from pathlib import Path
import re

from homeassistant.helpers import entity_registry as er
import yaml

BESTAND = Path(__file__).parents[2] / "dashboard/zendure_integratie_dashboard.yaml"
ENTITEIT = re.compile(r"\b(?:binary_sensor|sensor|number|select|switch|button)\.\w+")


async def test_dashboard(hass, entry):
    tekst = BESTAND.read_text()
    assert len(yaml.safe_load(tekst)["views"]) == 2
    bestaat = {
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if not e.disabled
    }
    gebruikt = set(ENTITEIT.findall(tekst)) - {"button.press"}
    assert gebruikt - bestaat == set()
    # Elke instelling moet via het dashboard te wijzigen zijn.
    bediening = {e for e in bestaat if e.startswith(("number.", "select.", "switch."))}
    assert bediening - gebruikt == set()
