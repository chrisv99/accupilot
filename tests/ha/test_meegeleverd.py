"""Het meegeleverde dashboard komt bij de frontend aan."""

from unittest.mock import AsyncMock, MagicMock

from custom_components.accupilot import meegeleverd


async def test_dashboard_opvragen(hass, entry, hass_ws_client):
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "accupilot/dashboard"})
    antwoord = await client.receive_json()
    assert antwoord["success"]
    assert [v["path"] for v in antwoord["result"]["views"]][0] == "overzicht"


async def test_script_aanmelden(hass, entry, monkeypatch):
    toegevoegd = MagicMock()
    monkeypatch.setattr(meegeleverd, "add_extra_js_url", toegevoegd)
    http = MagicMock(async_register_static_paths=AsyncMock())
    monkeypatch.setattr(hass, "http", http, raising=False)
    hass.config.components.add("frontend")

    await meegeleverd.async_registreer_script(hass)

    pad = http.async_register_static_paths.await_args.args[0][0]
    assert pad.url_path == "/accupilot/strategie.js"
    assert meegeleverd.SCRIPT.is_file()
    assert toegevoegd.call_args.args[1].startswith("/accupilot/strategie.js?v=")
