"""De integratie in Home Assistant, van schakelaar tot commando."""

from datetime import timedelta
import time

from homeassistant.components.logbook import EVENT_LOGBOOK_ENTRY
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
)
import voluptuous as vol

from custom_components.accupilot.const import DOMAIN
from custom_components.accupilot.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.accupilot.kern.model import Besluit

RUST = {"inputLimit": 0, "outputLimit": 0, "smartMode": 0}


async def tik(hass, freezer, seconden=5, p1=None):
    freezer.tick(timedelta(seconds=seconden - 1))
    if p1 is not None:
        hass.states.async_set("sensor.p1", str(p1), {"unit_of_measurement": "W"})
    freezer.tick(timedelta(seconds=1))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


async def test_alle_namen_beginnen_met_accupilot(hass, entry):
    entiteiten = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(entiteiten) > 70
    for e in entiteiten:
        assert e.entity_id.split(".")[1].startswith("accupilot_")
    for s in hass.states.async_all():
        if DOMAIN in s.entity_id:
            assert s.attributes["friendly_name"].startswith("Accupilot ")


async def test_begint_met_meelezen(hass, entry, batterij, staat, doe, freezer):
    assert staat("switch.sturing") == "off"
    await doe("select.select_option", "modus", option="Nul op de meter")
    await tik(hass, freezer, p1=1000)
    assert staat("sensor.berekend_vermogen") == "-753"
    assert batterij.geschreven == []


async def test_sturing_aan_en_uit(hass, batterij, staat, doe, freezer):
    await doe("select.select_option", "modus", option="Nul op de meter")
    await doe("switch.turn_on", "sturing")
    await tik(hass, freezer, p1=1000)
    assert batterij.geschreven == [
        {"acMode": 2, "inputLimit": 0, "outputLimit": 753, "smartMode": 1}
    ]
    await tik(hass, freezer, p1=247)
    assert staat("sensor.toestand") == "Ontladen"
    assert batterij.velden["outputLimit"] == 1005
    await doe("switch.turn_off", "sturing")
    assert batterij.geschreven[-1] == RUST
    aantal = len(batterij.geschreven)
    await tik(hass, freezer, p1=2000)
    assert len(batterij.geschreven) == aantal


async def test_uitzetten_mislukt_hoorbaar(batterij, staat, doe):
    await doe("switch.turn_on", "sturing")
    batterij.schrijfbaar = False
    with pytest.raises(HomeAssistantError, match="niet gestopt"):
        await doe("switch.turn_off", "sturing")
    assert staat("switch.sturing") == "on"


@pytest.mark.parametrize("manier", ["ontladen", "stoppen"])
async def test_afsluiten_stopt_de_batterij(hass, entry, batterij, doe, manier):
    await doe("switch.turn_on", "sturing")
    await doe("select.select_option", "modus", option="Snel laden")
    assert batterij.velden["inputLimit"] == 2400
    if manier == "ontladen":
        await hass.config_entries.async_unload(entry.entry_id)
    else:
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert batterij.geschreven[-1] == RUST


async def test_afsluiten_tijdens_meelezen_doet_niets(hass, entry, batterij):
    await hass.config_entries.async_unload(entry.entry_id)
    assert batterij.geschreven == []


async def test_herstart_behoudt_alles_behalve_handmatig(
    hass, entry, batterij, staat, doe
):
    await doe("switch.turn_on", "sturing")
    await doe("number.set_value", "oplaadmarge", value=40)
    await doe("switch.turn_on", "bijladen")
    await doe("switch.turn_off", "uitgebreide_log")
    await doe("select.select_option", "modus", option="Handmatig")
    await doe("number.set_value", "handmatig_vermogen", value=500)
    assert batterij.velden["inputLimit"] == 500
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert staat("switch.sturing") == "on"
    assert staat("switch.bijladen") == "on"
    assert staat("switch.uitgebreide_log") == "off"
    assert staat("select.modus") == "Handmatig"
    assert float(staat("number.oplaadmarge")) == 40
    assert float(staat("number.handmatig_vermogen")) == 0
    assert batterij.velden["inputLimit"] == 0
    assert float(staat("sensor.energie_import")) == pytest.approx(100, abs=0.1)


async def test_handmatig_vermogen_vooraf_instellen(staat, doe):
    await doe("number.set_value", "handmatig_vermogen", value=-600)
    await doe("select.select_option", "modus", option="Handmatig")
    assert staat("sensor.berekend_vermogen") == "-600"
    await doe("select.select_option", "modus", option="Standby")
    assert float(staat("number.handmatig_vermogen")) == 0


async def test_handmatig_verloopt(hass, staat, doe, freezer):
    await doe("number.set_value", "handmatig_maximale_duur", value=1)
    await doe("select.select_option", "modus", option="Handmatig")
    await doe("number.set_value", "handmatig_vermogen", value=600)
    await tik(hass, freezer, 61)
    assert float(staat("number.handmatig_vermogen")) == 0
    assert staat("sensor.berekend_vermogen") == "0"


async def test_tegenstrijdige_instelling_geweigerd(staat, doe):
    with pytest.raises(ServiceValidationError, match="pendelen"):
        await doe("number.set_value", "ontladen_stoppen_onder", value=300)
    assert float(staat("number.ontladen_stoppen_onder")) == 100


async def test_standaardwaarden(staat, doe):
    await doe("number.set_value", "oplaadmarge", value=10)
    await doe("button.press", "standaardwaarden")
    assert float(staat("number.oplaadmarge")) == 50
    assert float(staat("number.max_fasestroom")) == 20


async def test_apparaat_niet_wijzigen_tijdens_meelezen(batterij, doe):
    with pytest.raises(ServiceValidationError, match="Sturing"):
        await doe("number.set_value", "minimaal_laadpercentage", value=20)
    assert batterij.geschreven == []


@pytest.mark.parametrize(
    ("actie", "sleutel", "data", "veld"),
    [
        ("number.set_value", "minimaal_laadpercentage", {"value": 20}, {"minSoc": 200}),
        ("number.set_value", "maximaal_laadpercentage", {"value": 90}, {"socSet": 900}),
        (
            "number.set_value",
            "omvormer_max_laden",
            {"value": 3000},
            {"chargeMaxLimit": 3000},
        ),
        (
            "number.set_value",
            "omvormer_max_ontladen",
            {"value": 3000},
            {"inverseMaxPower": 3000},
        ),
        ("select.select_option", "noodstroom", {"option": "Eco"}, {"gridOffMode": 1}),
        ("select.select_option", "noodstroom", {"option": "Uit"}, {"gridOffMode": 2}),
        ("switch.turn_on", "pv_teruglevering", {}, {"gridReverse": 1}),
        ("switch.turn_off", "pv_teruglevering", {}, {"gridReverse": 2}),
    ],
)
async def test_apparaat_instellen(batterij, doe, actie, sleutel, data, veld):
    await doe("switch.turn_on", "sturing")
    await doe(actie, sleutel, **data)
    assert batterij.geschreven == [veld]


async def test_instelling_uit_ram_gaat_mee_naar_flash(batterij, doe):
    await doe("switch.turn_on", "sturing")
    await doe("select.select_option", "modus", option="Snel laden")
    await doe("number.set_value", "minimaal_laadpercentage", value=20)
    await doe("switch.turn_off", "sturing")
    assert batterij.geschreven[-1] == RUST | {"minSoc": 200}


async def test_opdracht_verloopt(hass, staat, doe, freezer):
    await doe(
        f"{DOMAIN}.geef_opdracht", modus="Snel laden", vermogen=1500, duur=1, reden="x"
    )
    assert staat("sensor.berekend_vermogen") == "1500"
    assert staat("sensor.opdracht") == "Snel laden"
    assert staat("select.modus") == "Standby"
    await tik(hass, freezer, 61)
    assert staat("sensor.berekend_vermogen") == "0"
    assert staat("sensor.opdracht") == "Geen"


async def test_opdracht_stoppen_en_modus_kiezen(staat, doe):
    for stop in (
        (f"{DOMAIN}.stop_opdracht", None, {}),
        ("select.select_option", "modus", {"option": "Standby"}),
    ):
        await doe(f"{DOMAIN}.geef_opdracht", modus="Snel ontladen", duur=15)
        assert staat("sensor.opdracht") == "Snel ontladen"
        await doe(stop[0], stop[1], **stop[2])
        assert staat("sensor.opdracht") == "Geen"


async def test_onjuiste_opdracht(doe):
    with pytest.raises(ServiceValidationError, match="vermogen"):
        await doe(f"{DOMAIN}.geef_opdracht", modus="Handmatig", duur=15)
    with pytest.raises(vol.Invalid):
        await doe(f"{DOMAIN}.geef_opdracht", modus="Dynamisch", duur=15)


async def test_tellers(staat, doe):
    assert float(staat("sensor.energie_import")) == 100
    assert float(staat("sensor.rte")) == 80
    await doe(f"{DOMAIN}.zet_tellers", energie_import=268.5, energie_export=227.61)
    assert float(staat("sensor.energie_import")) == 268.5
    assert float(staat("sensor.energie_export")) == 227.61


@pytest.fixture
def log(hass):
    """De teksten die in het logboek komen."""
    gebeurtenissen = async_capture_events(hass, EVENT_LOGBOOK_ENTRY)
    return lambda: [e.data["message"] for e in gebeurtenissen]


async def test_gemiste_uitlezing_valt_niet_op(hass, batterij, staat, freezer, log):
    for _ in range(3):  # twee missers, dan weer goed: de telling begint opnieuw
        batterij.bereikbaar = False
        await tik(hass, freezer)
        await tik(hass, freezer)
        assert staat("sensor.laadpercentage") == "50"
        assert staat("binary_sensor.probleem") == "off"
        batterij.bereikbaar = True
        await tik(hass, freezer)
    assert log() == []


async def test_onbereikbaar_en_terug(hass, batterij, staat, freezer, log):
    batterij.bereikbaar = False
    for _ in range(5):
        await tik(hass, freezer)
    assert staat("sensor.laadpercentage") == "unavailable"
    assert staat("binary_sensor.probleem") == "on"
    batterij.bereikbaar = True
    await tik(hass, freezer)
    assert staat("sensor.laadpercentage") == "50"
    assert staat("binary_sensor.probleem") == "off"
    assert len(log()) == 2
    assert "3 keer achter elkaar onbereikbaar" in log()[0]
    assert "weer bereikbaar" in log()[1]


async def test_gemist_commando_gaat_stil_opnieuw(
    hass, batterij, staat, doe, freezer, log
):
    await doe("switch.turn_on", "sturing")
    batterij.missers = 2
    await doe("select.select_option", "modus", option="Snel laden")
    assert staat("binary_sensor.probleem") == "off"
    await tik(hass, freezer)
    assert staat("binary_sensor.probleem") == "off"
    await tik(hass, freezer)
    assert batterij.velden["inputLimit"] == 2400
    assert not any("aangekomen" in t or "komen" in t for t in log())


async def test_drie_gemiste_commandos_geven_een_melding(
    hass, batterij, staat, doe, freezer, log
):
    await doe("switch.turn_on", "sturing")
    batterij.schrijfbaar = False
    await doe("select.select_option", "modus", option="Snel laden")
    for _ in range(4):
        await tik(hass, freezer)
    assert staat("binary_sensor.probleem") == "on"
    assert sum("niet aangekomen" in t for t in log()) == 1
    batterij.schrijfbaar = True
    await tik(hass, freezer)
    assert batterij.velden["inputLimit"] == 2400
    assert staat("binary_sensor.probleem") == "off"
    assert "komen weer aan" in log()[-1]


async def test_melding_vervalt_als_er_niets_meer_te_sturen_is(
    hass, batterij, staat, doe, freezer
):
    await doe("switch.turn_on", "sturing")
    batterij.schrijfbaar = False
    await doe("select.select_option", "modus", option="Snel laden")
    for _ in range(3):
        await tik(hass, freezer)
    assert staat("binary_sensor.probleem") == "on"
    await doe("select.select_option", "modus", option="Standby")
    assert staat("binary_sensor.probleem") == "off"


async def test_uitzetten_en_instellen_houden_vol(batterij, staat, doe):
    await doe("switch.turn_on", "sturing")
    batterij.missers = 2
    await doe("number.set_value", "minimaal_laadpercentage", value=20)
    assert batterij.velden["minSoc"] == 200
    batterij.missers = 2
    await doe("switch.turn_off", "sturing")
    assert batterij.geschreven[-1] == RUST
    assert staat("switch.sturing") == "off"


@pytest.mark.parametrize("sturing", [True, False])
async def test_uitgebreide_log(hass, batterij, staat, doe, freezer, log, sturing):
    if sturing:
        await doe("switch.turn_on", "sturing")
    await doe("select.select_option", "modus", option="Nul op de meter")
    await tik(hass, freezer, p1=1000)
    await tik(hass, freezer, p1=247 if sturing else 1000)
    voor = "" if sturing else "(meelezen) "
    assert log()[-1] == f"{voor}⚡ Ontladen bijgesteld naar 1005 W"
    assert "gestart" in staat("sensor.laatste_actie")
    aantal = len(log())
    await tik(hass, freezer, p1=-5 if sturing else 1000)
    assert len(log()) == aantal, "gelijk vermogen geeft geen regel"
    await doe("switch.turn_off", "uitgebreide_log")
    await tik(hass, freezer, p1=300 if sturing else 1500)
    assert staat("sensor.berekend_vermogen") != "-1005"
    assert len(log()) == aantal


async def test_bijstelling_pas_in_de_log_als_hij_is_aangekomen(
    hass, batterij, doe, freezer, log
):
    await doe("switch.turn_on", "sturing")
    await doe("select.select_option", "modus", option="Nul op de meter")
    await tik(hass, freezer, p1=1000)
    batterij.missers = 1
    await tik(hass, freezer, p1=247)
    assert not any("bijgesteld" in t for t in log())
    await tik(hass, freezer, p1=247)
    assert sum("bijgesteld naar 1005 W" in t for t in log()) == 1


async def test_p1_valt_weg(hass, staat, doe, freezer):
    await doe("select.select_option", "modus", option="Nul op de meter")
    await tik(hass, freezer, p1=1000)
    hass.states.async_set("sensor.p1", "unavailable")
    await tik(hass, freezer)
    assert staat("sensor.berekend_vermogen") == "-753"
    await tik(hass, freezer, 60)
    assert staat("sensor.berekend_vermogen") == "0"
    assert staat("binary_sensor.probleem") == "on"


async def test_gelijke_p1_waarde_is_niet_bevroren(hass, staat, doe, freezer):
    await doe("select.select_option", "modus", option="Nul op de meter")
    for _ in range(20):
        await tik(hass, freezer, p1=1000)
    assert staat("sensor.berekend_vermogen") == "-1005"


async def test_p1_in_kilowatt(hass, entry, staat, freezer):
    hass.states.async_set("sensor.p1", "1.5", {"unit_of_measurement": "kW"})
    await tik(hass, freezer)
    assert float(staat("sensor.p1_vermogen")) == 1500


async def test_log(hass, staat, doe):
    log = async_capture_events(hass, EVENT_LOGBOOK_ENTRY)
    await doe("select.select_option", "modus", option="Snel laden")
    teksten = [e.data["message"] for e in log]
    assert teksten[0] == "(meelezen) ⚙️ Modus gekozen: Snel laden"
    assert "Laden gestart met 2400 W" in teksten[1]
    assert staat("sensor.laatste_actie") == teksten[1]


async def test_regeldetails(hass, doe):
    await doe("select.select_option", "modus", option="Snel laden")
    uitkomst = await hass.services.async_call(
        DOMAIN, "regeldetails", {"aantal": 1}, blocking=True, return_response=True
    )
    assert uitkomst["regels"][0]["nieuw_vermogen"] == 2400
    assert uitkomst["regels"][0]["reden"] == "Modus Snel laden"


async def test_diagnose_zonder_serienummer_en_adres(hass, entry):
    tekst = str(await async_get_config_entry_diagnostics(hass, entry))
    for geheim in ("TEST00000000001", "TESTPACK0000001", "192.0.2.10"):
        assert geheim not in tekst


async def test_regelinterval(hass, entry, batterij, doe):
    await doe("number.set_value", "regelinterval", value=10)
    assert entry.runtime_data.update_interval == timedelta(seconds=10)


async def test_acties_zonder_geladen_integratie(hass, entry):
    await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError, match="niet geladen"):
        await hass.services.async_call(DOMAIN, "stop_opdracht", {}, blocking=True)


async def test_instelling_gaat_vanzelf_mee_bij_stilstand(hass, batterij, doe, freezer):
    await doe("switch.turn_on", "sturing")
    await doe("select.select_option", "modus", option="Snel laden")
    await doe("number.set_value", "maximaal_laadpercentage", value=90)
    await doe("select.select_option", "modus", option="Standby")
    await tik(hass, freezer, 15 * 60)
    assert batterij.geschreven[-1] == RUST | {"socSet": 900}


async def test_reden_begint_met_een_hoofdletter(staat, doe):
    assert staat("sensor.reden") == "Modus Standby"
    await doe("select.select_option", "modus", option="Nul op de meter")
    assert staat("sensor.reden") == "Nul op de meter"


async def opdracht(doe, modus="Snel laden", duur=15):
    await doe(f"{DOMAIN}.geef_opdracht", modus=modus, duur=duur)


async def test_externe_opdrachten_uit_stopt_en_negeert(staat, doe, log):
    assert staat("switch.externe_opdrachten") == "on"
    await opdracht(doe)
    assert staat("sensor.berekend_vermogen") == "2400"
    await doe("switch.turn_off", "externe_opdrachten")
    assert staat("sensor.opdracht") == "Geen"
    assert staat("sensor.berekend_vermogen") == "0"
    for _ in range(3):
        await opdracht(doe)
    assert staat("sensor.opdracht") == "Geen"
    assert sum("genegeerd" in t for t in log()) == 1
    await doe("switch.turn_on", "externe_opdrachten")
    assert staat("sensor.opdracht") == "Geen", "een oude opdracht komt niet terug"
    await opdracht(doe)
    assert staat("sensor.opdracht") == "Snel laden"


async def test_externe_opdrachten_uit_stopt_de_batterij(batterij, doe):
    await doe("switch.turn_on", "sturing")
    await opdracht(doe)
    assert batterij.velden["inputLimit"] == 2400
    await doe("switch.turn_off", "externe_opdrachten")
    assert batterij.velden["inputLimit"] == 0


@pytest.mark.parametrize("keuze", ["Snel ontladen", "Standby"])
async def test_eigen_keuze_tijdens_opdracht_wint_blijvend(staat, doe, keuze):
    # Ook als je de modus kiest die al gekozen was (Standby).
    await opdracht(doe)
    await doe("select.select_option", "modus", option=keuze)
    assert staat("switch.externe_opdrachten") == "off"
    await opdracht(doe)
    assert staat("sensor.opdracht") == "Geen"
    assert staat("select.modus") == keuze


async def test_eigen_keuze_zonder_opdracht_laat_de_schakelaar_aan(
    hass, staat, doe, freezer
):
    await doe("select.select_option", "modus", option="Nul op de meter")
    assert staat("switch.externe_opdrachten") == "on"
    await opdracht(doe, duur=1)
    await tik(hass, freezer, 61)
    await doe("select.select_option", "modus", option="Standby")
    assert staat("switch.externe_opdrachten") == "on"


async def test_externe_opdrachten_blijven_uit_na_herstart(hass, entry, staat, doe):
    await doe("switch.turn_off", "externe_opdrachten")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert staat("switch.externe_opdrachten") == "off"
    await opdracht(doe)
    assert staat("sensor.opdracht") == "Geen"


async def test_reden_bij_berekend_vermogen_met_hoofdletter(hass, doe):
    await doe("select.select_option", "modus", option="Nul op de meter")
    attr = hass.states.get(f"sensor.{DOMAIN}_berekend_vermogen").attributes
    assert attr["reden"] == "Nul op de meter"


async def test_oude_bijlaadgrens_wordt_opgeruimd(hass, entry, staat):
    register = er.async_get(hass)
    oud = register.async_get_or_create(
        "number", DOMAIN, f"{DOMAIN}_bijladen_onder", config_entry=entry
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert register.async_get(oud.entity_id) is None
    assert staat("number.bijladen_daling") == "3"


async def _herstart_met_opdracht(hass, entry, doe, sturing=True):
    hass.states.async_set("sensor.p1", "800", {"unit_of_measurement": "W"})
    if sturing:
        await doe("switch.turn_on", "sturing")
    await doe("select.select_option", "modus", option="Nul op de meter")
    await opdracht(doe, modus="Alleen laden")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def _p1(hass, freezer, watt, keer=1):
    """Een paar regelstappen verder, elke keer met een verse P1-meting."""
    for _ in range(keer):
        freezer.tick(3)
        hass.states.async_set(
            "sensor.p1", str(watt), {"unit_of_measurement": "W"}, force_update=True
        )
        await tik(hass, freezer)


async def test_na_herstart_eerst_stil_wachten_op_opdracht(
    hass, entry, batterij, staat, doe, freezer
):
    await _herstart_met_opdracht(hass, entry, doe)
    batterij.geschreven.clear()
    await _p1(hass, freezer, 800, 3)
    assert staat("sensor.berekend_vermogen") == "0"
    attr = hass.states.get(f"sensor.{DOMAIN}_berekend_vermogen").attributes
    assert attr["reden"] == "Wacht op een opdracht na de herstart"
    await opdracht(doe, modus="Alleen laden")
    await _p1(hass, freezer, 800, 12)
    assert staat("sensor.opdracht") == "Alleen laden"
    assert staat("sensor.berekend_vermogen") == "0"
    assert not batterij.geschreven  # blijft in Flash, ook geen relaiswissel
    assert staat("switch.externe_opdrachten") == "on"


async def test_na_herstart_geen_opdracht_dan_eigen_modus(
    hass, entry, staat, doe, freezer, log
):
    await _herstart_met_opdracht(hass, entry, doe)
    begin = time.time()
    while entry.runtime_data.wacht_op_opdracht:
        assert staat("sensor.berekend_vermogen") == "0"
        await _p1(hass, freezer, 800)
        assert time.time() - begin < 90
    assert time.time() - begin >= 55
    await _p1(hass, freezer, 800, 2)
    assert int(staat("sensor.berekend_vermogen")) < 0
    assert "⌛ Geen opdracht gekregen, modus Nul op de meter geldt" in log()


async def test_log_noemt_de_echte_modus(hass, entry, staat, doe, freezer, log):
    await doe("switch.turn_on", "sturing")
    await doe("select.select_option", "modus", option="Nul op de meter")
    await _p1(hass, freezer, 800, 2)
    assert int(staat("sensor.berekend_vermogen")) < 0
    await opdracht(doe, modus="Alleen laden")
    assert "⏹️ Ontladen gestopt: modus Alleen laden" in log()


async def test_zonder_opdracht_niet_wachten_na_herstart(hass, entry, staat, doe):
    await doe("select.select_option", "modus", option="Nul op de meter")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert not entry.runtime_data.wacht_op_opdracht


async def test_tweede_herstart_tijdens_wachten_wacht_opnieuw(hass, entry, doe):
    await _herstart_met_opdracht(hass, entry, doe)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.wacht_op_opdracht


@pytest.mark.parametrize("hoe", ["modus", "schakelaar", "stop"])
async def test_zelf_ingrijpen_stopt_het_wachten(hass, entry, staat, doe, hoe):
    await _herstart_met_opdracht(hass, entry, doe)
    if hoe == "modus":
        await doe("select.select_option", "modus", option="Snel laden")
        assert int(staat("sensor.berekend_vermogen")) > 0
    elif hoe == "schakelaar":
        await doe("switch.turn_off", "externe_opdrachten")
    else:
        await doe("accupilot.stop_opdracht")
    assert not entry.runtime_data.wacht_op_opdracht
    uit = "on" if hoe == "stop" else "off"
    assert staat("switch.externe_opdrachten") == uit


async def test_geen_bijstelling_in_de_log_als_de_batterij_zelf_minder_doet(entry, log):
    """Bijna vol: het commando zakt uit voorzorg, de batterij merkt er niets van."""
    c = entry.runtime_data
    c._gelogd_vermogen = 4000
    c._log_bijstelling(Besluit(vermogen=3800, fase_voorzorg=True), True)
    c._log_bijstelling(Besluit(vermogen=4000), True)
    assert not any("bijgesteld" in x for x in log())
    c._log_bijstelling(Besluit(vermogen=3000, reden="x, begrensd door de fase"), True)
    assert any("3000 W, begrensd door de fase" in x for x in log())
