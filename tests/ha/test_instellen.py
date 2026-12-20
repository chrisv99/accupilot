"""Toevoegen en wijzigen via het scherm."""

from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.zendure_integratie.const import DOMAIN

from .conftest import DATA


async def test_toevoegen(hass, batterij):
    stap = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert stap["type"] is FlowResultType.FORM
    batterij.bereikbaar = False
    stap = await hass.config_entries.flow.async_configure(stap["flow_id"], dict(DATA))
    assert stap["errors"] == {"ip_adres": "niet_bereikbaar"}
    batterij.bereikbaar = True
    stap = await hass.config_entries.flow.async_configure(
        stap["flow_id"], DATA | {"ip_adres": " 192.0.2.10 "}
    )
    assert stap["type"] is FlowResultType.CREATE_ENTRY
    assert stap["data"] == DATA
    await hass.async_block_till_done()


async def test_maar_een_batterij(hass, entry):
    stap = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert stap["reason"] == "single_instance_allowed"


async def test_wijzigen(hass, entry, batterij):
    hass.config_entries.async_update_entry(entry, unique_id="TEST00000000001")
    stap = await entry.start_reconfigure_flow(hass)
    nieuw = {
        "ip_adres": "192.0.2.20",
        "p1_sensor": "sensor.p1",
        "fase_stroom_sensor": "sensor.fase",
    }
    stap = await hass.config_entries.flow.async_configure(stap["flow_id"], nieuw)
    await hass.async_block_till_done()
    assert stap["reason"] == "reconfigure_successful"
    assert entry.data["ip_adres"] == "192.0.2.20"
    assert entry.data["start_import"] == 100
    assert entry.runtime_data.fasebewaking


async def test_wijzigen_naar_andere_batterij(hass, entry):
    stap = await entry.start_reconfigure_flow(hass)
    stap = await hass.config_entries.flow.async_configure(
        stap["flow_id"], {"ip_adres": "192.0.2.20", "p1_sensor": "sensor.p1"}
    )
    assert stap["reason"] == "andere_batterij"
