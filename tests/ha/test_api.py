"""Berichten van en naar de batterij."""

from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

from custom_components.zendure_integratie.api import VerbindingFout, ZendureApi
from tests.rapporten import rapport_json

LEES = "http://192.0.2.10/properties/report"
SCHRIJF = "http://192.0.2.10/properties/write"


@pytest.fixture
async def api(hass, aioclient_mock):
    return ZendureApi(async_get_clientsession(hass), "192.0.2.10")


async def test_lezen(api, aioclient_mock):
    aioclient_mock.get(LEES, json=rapport_json(electricLevel=42))
    rapport, ruw = await api.lees()
    assert rapport.soc == ruw["properties"]["electricLevel"] == 42


async def test_schrijven(api, aioclient_mock):
    aioclient_mock.post(SCHRIJF, json={"code": 200})
    await api.schrijf("SN1", {"acMode": 1, "inputLimit": 500})
    assert aioclient_mock.mock_calls[0][2] == {
        "sn": "SN1",
        "properties": {"acMode": 1, "inputLimit": 500},
    }


@pytest.mark.parametrize(
    "antwoord",
    [{"status": 500}, {"text": "geen json"}, {"json": {}}, {"exc": TimeoutError()}],
)
async def test_fouten(api, aioclient_mock, antwoord):
    aioclient_mock.get(LEES, **antwoord)
    with pytest.raises(VerbindingFout):
        await api.lees()


async def test_schrijffout(api, aioclient_mock):
    aioclient_mock.post(SCHRIJF, status=400)
    with pytest.raises(VerbindingFout):
        await api.schrijf("SN1", {"acMode": 1})
