"""Wijzigingen mogen het dashboard niet stukmaken: opbouw en JavaScript."""

import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest
import yaml

MAP = Path(__file__).parents[2] / "custom_components" / "accupilot"
DASHBOARD = yaml.safe_load((MAP / "dashboard.yaml").read_text())
SCRIPT = (MAP / "frontend" / "strategie.js").read_text()
# Een nieuwe soort kaart vraagt mogelijk iets extra's van de gebruiker: voeg
# die hier bewust toe en noem hem in de README.
KAARTEN = {"custom:echarts-card"}
PADEN = ["overzicht", "instellingen"]


def delen(deel):
    if isinstance(deel, dict):
        yield deel
        deel = list(deel.values())
    if isinstance(deel, list):
        for d in deel:
            yield from delen(d)


GRAFIEKEN = [d for d in delen(DASHBOARD) if d.get("type") == "custom:echarts-card"]


def javascript():
    """(soort, code) van elk stukje JavaScript in het dashboard."""
    for d in delen(DASHBOARD):
        for sleutel, waarde in d.items():
            if not isinstance(waarde, str):
                continue
            if m := re.fullmatch(r"\s*\[\[\[(.*)\]\]\]\s*", waarde, re.DOTALL):
                yield sleutel, m[1]
            elif sleutel in ("data_generator", "transform"):
                yield sleutel, waarde


def test_opbouw():
    assert [v["path"] for v in DASHBOARD["views"]] == PADEN
    for d in delen(DASHBOARD):
        if isinstance(soort := d.get("type"), str) and soort.startswith("custom:"):
            assert soort in KAARTEN
    for view in DASHBOARD["views"]:
        assert view["sections"]
        for sectie in view["sections"]:
            assert all("type" in kaart for kaart in sectie["cards"])


def test_grafieken():
    assert GRAFIEKEN
    for grafiek in GRAFIEKEN:
        assen = {a.get("id") for a in grafiek.get("yaxis", [])}
        assert grafiek["series"]
        for reeks in grafiek["series"]:
            assert reeks.get("entity"), reeks
            assert reeks.get("yaxis_id") is None or reeks["yaxis_id"] in assen, reeks


def test_lijnen_lopen_door():
    """Zonder data toont elke grafiek de laatst bekende waarde."""
    for grafiek in GRAFIEKEN:
        for reeks in grafiek["series"]:
            assert reeks.get("fill_raw") == "last", reeks["name"]


def test_javascript(tmp_path):
    """Een tikfout in de code geeft anders pas in de browser een lege kaart."""
    stukken = [("strategie.js", SCRIPT), *javascript()]
    bron = tmp_path / "stukken.json"
    bron.write_text(json.dumps(stukken))
    proef = (
        "function proef(t){return JSON.parse(t).filter(function(s){"
        "try{new Function(s[1]);return false}catch(e){return true}})"
        ".map(function(s){return s[0]})}"
    )
    if node := shutil.which("node"):
        code = proef + (
            "console.log(JSON.stringify(proef("
            f"require('fs').readFileSync({json.dumps(str(bron))},'utf8'))))"
        )
        opdracht = [node, "-e", code]
    elif osa := shutil.which("osascript"):
        code = proef + (
            "ObjC.import('Foundation');JSON.stringify(proef("
            "$.NSString.stringWithContentsOfFileEncodingError("
            f"{json.dumps(str(bron))},4,null).js))"
        )
        opdracht = [osa, "-l", "JavaScript", "-e", code]
    else:
        pytest.skip("geen JavaScript-motor (node of osascript)")
    uit = subprocess.run(opdracht, capture_output=True, text=True, check=True)
    assert json.loads(uit.stdout) == []


def test_strategie_hoort_bij_de_integratie():
    assert 'customElements.define("ll-strategy-dashboard-accupilot"' in SCRIPT
    assert 'type: "accupilot/dashboard"' in SCRIPT
    assert 'type: "accupilot",' in SCRIPT
    assert 'strategyType: "dashboard"' in SCRIPT


def _zichtbaar(regel, staat):
    """Reken een zichtbaarheidsregel na zoals Home Assistant dat doet."""
    if regel["condition"] == "or":
        return any(_zichtbaar(r, staat) for r in regel["conditions"])
    if regel["condition"] == "state":
        return staat in regel["state"]
    assert regel["condition"] == "numeric_state"
    try:
        getal = float(staat)
    except ValueError:
        return False
    return regel.get("above", -1e9) < getal < regel.get("below", 1e9)


@pytest.mark.parametrize(
    ("staat", "kleur"),
    [("0", "grey"), ("21", "grey"), ("22", "red"), ("40", "red"), ("unknown", "grey")],
)
def test_kalibratie_wordt_rood_vanaf_22_dagen(staat, kleur):
    tegels = [
        d
        for d in delen(DASHBOARD)
        if d.get("type") == "tile"
        and d["entity"] == "sensor.accupilot_laatste_kalibratie_dagen"
    ]
    zichtbaar = [
        t["color"] for t in tegels if all(_zichtbaar(r, staat) for r in t["visibility"])
    ]
    assert zichtbaar == [kleur]
