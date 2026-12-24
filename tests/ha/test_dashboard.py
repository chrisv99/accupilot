"""Het dashboard mag alleen entiteiten gebruiken die echt bestaan."""

from pathlib import Path
import re

from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.template import Template
import yaml

BESTAND = Path(__file__).parents[2] / "custom_components/accupilot/dashboard.yaml"
ENTITEIT = re.compile(r"\b(?:binary_sensor|sensor|number|select|switch|button)\.\w+")


def entiteiten(deel):
    """Elke entiteit op een kaart, van welke soort dan ook."""
    if isinstance(deel, list):
        return {e for d in deel for e in entiteiten(d)}
    if not isinstance(deel, dict):
        return set()
    gevonden = entiteiten(list(deel.values()))
    for sleutel in ("entity", "entity_id", "entities"):
        waarde = deel.get(sleutel, [])
        lijst = waarde if isinstance(waarde, list) else [waarde]
        gevonden |= {e for e in lijst if isinstance(e, str)}
    return gevonden


async def test_dashboard(hass, entry):
    tekst = BESTAND.read_text()
    assert len(yaml.safe_load(tekst)["views"]) == 2
    bestaat = {
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if not e.disabled
    }
    gebruikt = set(ENTITEIT.findall(tekst)) - {"button.press"}
    # Zo komt er ook geen tegel van je eigen huis mee naar GitHub.
    assert (gebruikt | entiteiten(yaml.safe_load(tekst))) - bestaat == set()
    # Elke instelling moet via het dashboard te wijzigen zijn.
    bediening = {e for e in bestaat if e.startswith(("number.", "select.", "switch."))}
    assert bediening - gebruikt == set()


async def test_teksten(hass, entry):
    """Elke tekstkaart laat zich uitrekenen."""

    def kaarten(deel):
        if isinstance(deel, dict):
            yield deel
            deel = list(deel.values())
        if isinstance(deel, list):
            for d in deel:
                yield from kaarten(d)

    teksten = [
        k["content"]
        for k in kaarten(yaml.safe_load(BESTAND.read_text()))
        if k.get("type") == "markdown"
    ]
    assert teksten
    for tekst in teksten:
        Template(tekst, hass).async_render(parse_result=False)
