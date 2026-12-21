"""Tellers voor energie, rendement, relais en Flash."""

import pytest

from custom_components.accupilot.kern.model import Rapport
from custom_components.accupilot.kern.tellers import Tellers
from tests.rapporten import rapport_json

NU = 1_000_000.0


def r(laden=0, ontladen=0, pack=None, **velden):
    return Rapport.van_json(
        rapport_json(pack, outputPackPower=laden, packInputPower=ontladen, **velden)
    )


def loop(t, rapport, seconden, begin=NU, dag="a", stap=5):
    for s in range(0, seconden + 1, stap):
        t.bijwerken(begin + s, dag, rapport)


def test_een_uur_laden():
    t = Tellers(energie_import=268.5)
    loop(t, r(laden=1000), 3600)
    assert t.energie_import == pytest.approx(269.5)
    assert t.import_vandaag == pytest.approx(1.0)
    assert t.energie_export == 0


def test_gemiddelde_tussen_twee_metingen():
    t = Tellers()
    t.bijwerken(NU, "a", r(ontladen=0))
    t.bijwerken(NU + 36, "a", r(ontladen=1000))
    assert t.energie_export == pytest.approx(0.005)


@pytest.mark.parametrize("gat", [61, 3600, -5, 0])
def test_onderbreking_telt_niet(gat):
    t = Tellers()
    t.bijwerken(NU, "a", r(laden=1000))
    t.bijwerken(NU + gat, "a", r(laden=1000))
    assert t.energie_import == 0


def test_nieuwe_dag():
    t = Tellers()
    loop(t, r(laden=1000), 3600)
    t.bijwerken(NU + 3605, "b", r(laden=1000))
    assert t.import_vandaag < 0.01
    assert t.energie_import > 1


def test_relais():
    t = Tellers()
    for i, stand in enumerate((1, 1, 2, 2, 1)):
        t.bijwerken(NU + 5 * i, "a", r(acMode=stand))
    assert t.relais_vandaag == 2


def test_kalibratie_alleen_bij_bereiken_van_100():
    t = Tellers()
    for i, soc in enumerate((99, 100, 100)):
        t.bijwerken(NU + 5 * i, "a", r(electricLevel=soc))
    assert t.laatste_kalibratie == NU + 5


def test_kalibratie_verspringt_niet_bij_herstart():
    t = Tellers(laatste_kalibratie=5.0)
    t.bijwerken(NU, "a", r(electricLevel=100))
    assert t.laatste_kalibratie == 5.0


def test_rendement():
    t = Tellers()
    assert (t.rte, t.rendement_laden, t.rendement_ontladen) == (None, None, None)
    loop(t, r(laden=1000, pack={"state": 1, "power": 950}), 3600)
    loop(t, r(ontladen=900, pack={"state": 2, "power": 1000}), 3600, NU + 3700)
    assert t.rendement_laden == 95
    assert t.rendement_ontladen == 90
    assert t.rte == 90
    t.bijwerken(NU + 3 * 86400, "c", r(laden=10))
    t.bijwerken(NU + 3 * 86400 + 5, "c", r(laden=10))
    assert t.rendement_laden is None, "ouder dan 24 uur telt niet mee"


def test_rustverbruik_telt_niet_mee_in_rendement():
    t = Tellers()
    loop(t, r(pack={"state": 2, "power": 5}), 20 * 3600)
    assert t.rendement_ontladen is None
    loop(t, r(ontladen=960, pack={"state": 2, "power": 1000}), 600, NU + 73_000)
    assert t.rendement_ontladen == 96


def test_onmogelijke_rte():
    assert Tellers(energie_import=1, energie_export=2).rte is None


def test_energie_in_de_accu():
    t = Tellers()
    rapport = r(electricLevel=50, minSoc=100, socSet=900)
    assert t.beschikbaar(rapport) == pytest.approx(0.4 * 8 * 0.95)
    assert t.benodigd(rapport) == pytest.approx(0.4 * 8 / 0.95, abs=0.01)
    assert t.beschikbaar(r(electricLevel=5)) == 0
    assert t.benodigd(r(electricLevel=100)) == 0


def test_opslaan_en_teruglezen():
    t = Tellers()
    loop(t, r(laden=1000), 600)
    kopie = Tellers.van_dict({**t.als_dict(), "onbekend": 1})
    assert kopie == t
    assert Tellers.van_dict(None) == Tellers()
