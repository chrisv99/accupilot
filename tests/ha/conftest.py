"""Home Assistant met een nagebootste batterij."""

from typing import Any

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.zendure_integratie import coordinator
from custom_components.zendure_integratie.api import VerbindingFout, ZendureApi
from custom_components.zendure_integratie.const import DOMAIN, NAAM
from custom_components.zendure_integratie.kern.model import Rapport
from tests.rapporten import rapport_json

DATA = {
    "ip_adres": "192.0.2.10",
    "p1_sensor": "sensor.p1",
    "max_fasestroom": 20,
    "start_import": 100.0,
    "start_export": 80.0,
}


class NepBatterij:
    """Onthoudt wat er geschreven is en voert het uit."""

    def __init__(self) -> None:
        self.velden: dict[str, Any] = {}
        self.geschreven: list[dict[str, int]] = []
        self.bereikbaar = self.schrijfbaar = True
        self.missers = 0  # zoveel schrijfacties mislukken nog

    def lees(self) -> tuple[Rapport, dict[str, Any]]:
        if not self.bereikbaar:
            raise VerbindingFout("stil")
        v = self.velden
        laden = v.get("inputLimit", 0) if v.get("acMode") == 1 else 0
        ontladen = v.get("outputLimit", 0) if v.get("acMode", 2) == 2 else 0
        data = rapport_json(
            **{
                "outputPackPower": laden,
                "gridInputPower": laden,
                "packInputPower": ontladen,
                "outputHomePower": ontladen,
                **v,
            }
        )
        return Rapport.van_json(data), data

    def schrijf(self, waarden: dict[str, int]) -> None:
        if not (self.bereikbaar and self.schrijfbaar):
            raise VerbindingFout("stil")
        if self.missers:
            self.missers -= 1
            raise VerbindingFout("pakketje kwijt")
        self.geschreven.append(waarden)
        self.velden.update(waarden)


@pytest.fixture(autouse=True)
def eigen_integraties(enable_custom_integrations):
    """Sta de integratie uit deze map toe."""


@pytest.fixture
def batterij(monkeypatch) -> NepBatterij:
    nep = NepBatterij()

    async def lees(self):
        return nep.lees()

    async def schrijf(self, sn, waarden):
        nep.schrijf(waarden)

    monkeypatch.setattr(coordinator, "HERHAAL_PAUZE", 0)
    monkeypatch.setattr(ZendureApi, "lees", lees)
    monkeypatch.setattr(ZendureApi, "schrijf", schrijf)
    return nep


@pytest.fixture
async def entry(hass: HomeAssistant, batterij) -> MockConfigEntry:
    """Een geladen integratie die alleen meeleest."""
    hass.states.async_set("sensor.p1", "0", {"unit_of_measurement": "W"})
    entry = MockConfigEntry(domain=DOMAIN, title=NAAM, data=DATA, unique_id="TEST")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
def doe(hass: HomeAssistant, entry):
    """Roep een actie aan op een entiteit van de integratie."""

    async def _doe(actie: str, sleutel: str | None = None, **data: Any) -> None:
        domein, naam = actie.split(".")
        if sleutel:
            data["entity_id"] = f"{domein}.{DOMAIN}_{sleutel}"
        await hass.services.async_call(domein, naam, data, blocking=True)
        await hass.async_block_till_done()

    return _doe


@pytest.fixture
def staat(hass: HomeAssistant, entry):
    """Lees de toestand van een entiteit van de integratie."""

    def _staat(naam: str) -> str:
        domein, sleutel = naam.split(".")
        return hass.states.get(f"{domein}.{DOMAIN}_{sleutel}").state

    return _staat
