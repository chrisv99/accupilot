"""Lezen van het rapport van de batterij."""

import pytest

from custom_components.zendure_integratie.kern.model import Rapport, RapportFout
from tests.rapporten import rapport_json


def lees(pack=None, **velden):
    return Rapport.van_json(rapport_json(pack, **velden))


def test_basis():
    r = lees()
    assert (r.soc, r.min_soc, r.max_soc) == (50, 10, 100)
    assert r.omvormer_temperatuur == 24.0
    assert r.pack.temperatuur == 11.9
    assert r.spanning == 25.89
    assert r.pack.capaciteit == 8.0
    assert r.vermogen == 0


@pytest.mark.parametrize(
    ("velden", "vermogen"),
    [
        ({"outputPackPower": 500}, 500),
        ({"packInputPower": 700}, -700),
        # Zon erbij: alleen kijken naar wat er van en naar het net loopt.
        ({"outputPackPower": 900, "gridInputPower": 300, "solarInputPower": 600}, 300),
        ({"packInputPower": 0, "outputHomePower": 400, "solarInputPower": 400}, -400),
        # Noodstroom telt niet mee als levering aan het huis.
        ({"packInputPower": 500, "outputHomePower": 300, "gridOffPower": 200}, -300),
    ],
)
def test_vermogen(velden, vermogen):
    assert lees(**velden).vermogen == vermogen


@pytest.mark.parametrize(("ruw", "limiet"), [(0, 0), (1, 1), (2, 2), (16, 0), (18, 2)])
def test_soc_limiet(ruw, limiet):
    assert lees(socLimit=ruw).soc_limiet == limiet


def test_nieuwe_firmware_geeft_zelf_capaciteit():
    assert lees(pack={"batRateEngkWh": 7.5}).pack.capaciteit == 7.5


def test_ander_model_heeft_andere_capaciteit():
    data = rapport_json()
    data["product"] = "solarFlow2400AC"
    assert Rapport.van_json(data).pack.capaciteit == 1.92


def test_zonder_packdata():
    data = rapport_json()
    data["packData"] = []
    assert Rapport.van_json(data).pack.capaciteit is None


@pytest.mark.parametrize("data", [None, [], {}, {"properties": {}}, {"sn": "x"}])
def test_onbruikbaar(data):
    with pytest.raises(RapportFout):
        Rapport.van_json(data)


@pytest.mark.parametrize("veld", ["electricLevel", "acMode", "smartMode", "minSoc"])
def test_verplicht_veld_ontbreekt(veld):
    with pytest.raises(RapportFout, match=veld):
        lees(**{veld: None})


def test_tekst_in_plaats_van_getal():
    with pytest.raises(RapportFout):
        lees(electricLevel="veel")
