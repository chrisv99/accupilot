"""Alle situaties waarin de regelaar een beslissing neemt."""

from itertools import permutations

import pytest

from custom_components.accupilot.kern.model import Instellingen, Meting, Modus

from .huis import Huis

# ── Nul op de meter: starten ───────────────────────────────────────────────


@pytest.mark.parametrize(
    ("vraag", "vermogen"),
    [
        (0, 0),
        (149, 0),
        (150, 0),
        (151, -117),  # (151 + 5) x 75%
        (1000, -753),
        (-399, 0),
        (-400, 0),
        (-401, 263),  # (401 - 50) x 75%
        (-2000, 1462),
    ],
)
def test_startgrenzen(vraag, vermogen):
    assert Huis(vraag=vraag).stap().vermogen == vermogen


def test_regelt_naar_nul():
    h = Huis(vraag=1000)
    h.stappen(3)
    assert h.vraag + h.vermogen == -5
    h.vraag = 1600
    h.stap()
    assert h.vraag + h.vermogen == -5


def test_laden_houdt_marge():
    h = Huis(vraag=-1500)
    h.stappen(3)
    assert h.vraag + h.vermogen == -50


def test_wacht_tot_batterij_stilstaat():
    h = Huis(vraag=1000)
    h.vast_vermogen = -30
    assert h.stap().vermogen == 0
    h.vast_vermogen = -29
    assert h.stap().vermogen < 0


# ── Nul op de meter: stoppen ───────────────────────────────────────────────


@pytest.mark.parametrize(
    ("begin", "grensvraag"),
    [(1000, 95), (-1500, -250)],  # doel precies op 100 W en op 200 W
)
def test_stopgrens(begin, grensvraag):
    stap = -1 if begin > 0 else 1
    h = Huis(vraag=begin)
    h.stappen(3)
    h.vraag = grensvraag
    h.stappen(60)
    assert h.vermogen != 0, "op de grens loopt hij door"
    h.vraag = grensvraag + stap
    h.stappen(12)
    assert h.vermogen != 0, "binnen de vertraging loopt hij door"
    h.stap()
    assert h.vermogen == 0


def test_korte_dip_stopt_niet():
    h = Huis(vraag=-1500)
    h.stappen(3)
    for _ in range(5):
        h.vraag = -150
        h.stappen(10)
        h.vraag = -1500
        h.stap()
        assert h.vermogen == 1450


def test_vertraging_nul_stopt_meteen():
    h = Huis(vraag=1000, ontladen_stopvertraging=0)
    h.stappen(3)
    h.vraag = 50
    assert h.stap().vermogen == 0


def test_stopgrens_nul_regelt_door_tot_nul():
    h = Huis(vraag=1000, ontladen_stoppen_onder=0)
    h.stappen(3)
    h.vraag = 1
    h.stappen(100)
    assert h.vermogen == -6
    h.vraag = -5
    h.stap()
    assert h.vermogen == 0


def test_na_stoppen_start_hij_pas_boven_de_startgrens():
    h = Huis(vraag=1000)
    h.stappen(3)
    h.vraag = 50
    h.stappen(20)
    h.vraag = 140
    assert h.stappen(20).vermogen == 0


@pytest.mark.parametrize(
    ("begin", "weg", "te_weinig", "genoeg"),
    [
        (-1500, 27, -57, -401),  # de 7 W uit de praktijktest
        (-1500, 27, -400, -401),
        (1000, -20, 20, 151),
        (1000, -20, 150, 151),
    ],
)
def test_na_nul_watt_geldt_de_startgrens(begin, weg, te_weinig, genoeg):
    h = Huis(vraag=begin)
    h.stappen(3)
    h.vraag = weg
    h.stap()
    assert h.vermogen == 0
    assert "gestopt" in h.log[-1]
    regels = len(h.log)
    h.vraag = te_weinig
    h.stappen(5)
    assert h.vermogen == 0
    assert len(h.log) == regels, "geen melding zonder echte start"
    h.vraag = genoeg
    h.stap()
    assert h.vermogen * begin < 0
    assert "gestart" in h.log[-1]


def test_wissel_naar_andere_richting_wacht_niet_op_stopvertraging():
    h = Huis(vraag=1000, wisselvertraging=10)
    h.stappen(3)
    h.vraag = -2000
    h.stap()
    assert h.vermogen == 0
    h.stap()
    assert h.vermogen == 0, "wisselvertraging loopt nog"
    h.stap()
    assert h.vermogen > 0


def test_wisselvertraging_instelbaar():
    h = Huis(vraag=1000, wisselvertraging=60)
    h.stappen(3)
    h.vraag = -2000
    h.stappen(12)
    assert h.vermogen == 0
    h.stap()
    assert h.vermogen > 0


@pytest.mark.parametrize(
    ("modus", "vraag", "actief"),
    [
        (Modus.ALLEEN_LADEN, 1000, False),
        (Modus.ALLEEN_LADEN, -1000, True),
        (Modus.ALLEEN_ONTLADEN, 1000, True),
        (Modus.ALLEEN_ONTLADEN, -1000, False),
    ],
)
def test_een_richting(modus, vraag, actief):
    assert bool(Huis(modus, vraag).stappen(3).vermogen) is actief


def test_van_nom_naar_alleen_laden_stopt_ontladen():
    h = Huis(vraag=1000)
    h.stappen(3)
    h.modus = Modus.ALLEEN_LADEN
    assert h.stap().vermogen == 0


# ── P1 ─────────────────────────────────────────────────────────────────────


def test_bevroren_p1_laat_vermogen_niet_oplopen():
    h = Huis(vraag=1000)
    h.stap()
    h.p1_levend = False
    for _ in range(11):
        assert h.stap().vermogen == -753


@pytest.mark.parametrize("modus", [Modus.NOM, Modus.ALLEEN_ONTLADEN])
def test_bevroren_p1_stopt_na_wachttijd(modus):
    h = Huis(modus, vraag=1000)
    h.stappen(3)
    h.p1_levend = False
    h.stappen(11)
    assert h.vermogen < 0
    b = h.stappen(2)
    assert h.vermogen == 0
    assert b.problemen
    h.p1_levend = True
    b = h.stappen(3)
    assert h.vermogen < 0
    assert not b.problemen
    assert sum("P1-meting ontbreekt" in x for x in h.log) == 1
    assert sum("weer bruikbaar" in x for x in h.log) == 1


def test_zonder_p1_start_hij_niet():
    h = Huis(vraag=1000)
    h.p1_levend = False
    assert h.stappen(5).vermogen == 0


@pytest.mark.parametrize("modus", [Modus.SNEL_LADEN, Modus.STANDBY, Modus.HANDMATIG])
def test_andere_modi_hebben_geen_p1_nodig(modus):
    h = Huis(modus, handmatig_vermogen=500)
    h.p1_levend = False
    assert not h.stappen(30).problemen


# ── Handmatig ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("w", [50, 800, -50, -800])
def test_handmatig(w):
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=w)
    h.stap()
    assert h.vermogen == w


def test_handmatig_begrensd_op_maximum():
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=5000, max_laadvermogen=2000)
    assert h.stap().vermogen == 2000
    h.inst.handmatig_vermogen = -5000
    assert h.stap().vermogen == -4000


def test_handmatig_wisselt_richting_in_een_commando():
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=800)
    h.stap()
    h.inst.handmatig_vermogen = -600
    h.stap()
    assert h.commandos[-1] == {
        "acMode": 2,
        "inputLimit": 0,
        "outputLimit": 600,
        "smartMode": 1,
    }


def test_handmatig_maximale_duur():
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=800, handmatig_maximale_duur=10)
    h.stappen(120)
    assert h.vermogen == 800
    b = h.stap()
    assert b.handmatig_verlopen
    assert h.vermogen == 0


def test_handmatig_nieuwe_waarde_begint_duur_opnieuw():
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=800, handmatig_maximale_duur=10)
    h.stappen(100)
    h.inst.handmatig_vermogen = 900
    h.stappen(100)
    assert h.vermogen == 900


def test_handmatig_zonder_maximale_duur():
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=800, soc=20)
    h.stappen(5000)
    assert h.vermogen == 800


# ── Snel laden en ontladen ─────────────────────────────────────────────────


def test_snel_heeft_eigen_limieten():
    inst = {"snel_laadvermogen": 3600, "snel_ontlaadvermogen": 3000}
    inst |= {"max_laadvermogen": 1000, "max_ontlaadvermogen": 1000}
    assert Huis(Modus.SNEL_LADEN, **inst).stap().vermogen == 3600
    assert Huis(Modus.SNEL_ONTLADEN, **inst).stap().vermogen == -3000


@pytest.mark.parametrize(("gevraagd", "wordt"), [(1500, 1500), (9000, 3600)])
def test_opdracht_mag_lager_maar_niet_hoger(gevraagd, wordt):
    h = Huis(Modus.SNEL_LADEN, snel_laadvermogen=3600)
    h.opdracht_vermogen = gevraagd
    assert h.stap().vermogen == wordt


def test_omvormer_blijft_de_baas():
    h = Huis(Modus.SNEL_LADEN, snel_laadvermogen=4000)
    h.velden["chargeMaxLimit"] = 1200
    assert h.stap().vermogen == 1200


# ── SOC ────────────────────────────────────────────────────────────────────

ONTLADEND = [Modus.NOM, Modus.ALLEEN_ONTLADEN, Modus.HANDMATIG, Modus.SNEL_ONTLADEN]
LADEND = [Modus.NOM, Modus.ALLEEN_LADEN, Modus.HANDMATIG, Modus.SNEL_LADEN]


@pytest.mark.parametrize("modus", ONTLADEND)
@pytest.mark.parametrize(("soc", "mag"), [(9, False), (10, False), (11, True)])
def test_minimum_soc(modus, soc, mag):
    h = Huis(modus, vraag=1000, soc=soc, handmatig_vermogen=-500)
    assert (h.stap().vermogen < 0) is mag


@pytest.mark.parametrize("modus", LADEND)
@pytest.mark.parametrize(("soc", "mag"), [(89, True), (90, False), (91, False)])
def test_maximum_soc(modus, soc, mag):
    h = Huis(modus, vraag=-1000, soc=soc, handmatig_vermogen=500)
    h.velden["socSet"] = 900
    assert (h.stap().vermogen > 0) is mag


@pytest.mark.parametrize("modus", ONTLADEND)
def test_stopt_tijdens_ontladen_op_minimum(modus):
    h = Huis(modus, vraag=1000, soc=12, handmatig_vermogen=-500)
    h.stappen(2)
    h.velden["electricLevel"] = 10
    assert h.stap().vermogen == 0


def test_laden_loopt_op_100_procent_door_tot_de_batterij_stopt():
    h = Huis(Modus.SNEL_LADEN, soc=99)
    h.stap()
    h.velden["electricLevel"] = 100
    assert h.stap().vermogen > 0
    h.velden["socLimit"] = 1
    assert h.stap().vermogen == 0
    h.velden["socLimit"] = 0
    assert h.stap().vermogen == 0


@pytest.mark.parametrize("limiet", [2, 18])
def test_limiet_van_de_batterij_zelf(limiet):
    h = Huis(Modus.SNEL_ONTLADEN, soc=50)
    h.velden["socLimit"] = limiet
    assert h.stap().vermogen == 0


# ── SOC-bijladen ───────────────────────────────────────────────────────────


def bijlaadhuis(modus, soc=17, **kw):
    h = Huis(modus, soc=soc, bijladen_daling=3, bijlaadvermogen=1000, **kw)
    h.velden["minSoc"] = 200
    h.bijladen = True
    return h


@pytest.mark.parametrize(
    "modus", [Modus.STANDBY, Modus.NOM, Modus.ALLEEN_ONTLADEN, Modus.SNEL_ONTLADEN]
)
def test_bijladen(modus):
    h = bijlaadhuis(modus, soc=18)
    assert h.stap().vermogen == 0, "nog maar 2% onder het minimum"
    for soc, vermogen in ((17, 1000), (18, 1000), (19, 1000), (20, 0), (18, 0)):
        h.velden["electricLevel"] = soc
        assert h.stap().vermogen == vermogen, soc


def test_bijladen_wisselt_niet_af_met_ontladen():
    h = bijlaadhuis(Modus.NOM, soc=17, vraag=1500)
    h.stap()
    assert h.vermogen == 1000
    h.velden["electricLevel"] = 20
    h.stappen(200)
    assert h.vermogen == 0
    assert {c["acMode"] for c in h.commandos if "acMode" in c} == {1}


def test_bijladen_staat_standaard_uit():
    h = bijlaadhuis(Modus.STANDBY)
    h.bijladen = False
    assert h.stap().vermogen == 0


def test_bijladen_niet_op_de_grens():
    assert bijlaadhuis(Modus.STANDBY, soc=20).stap().vermogen == 0


def test_bijladen_gaat_handmatig_niet_voor():
    assert bijlaadhuis(Modus.HANDMATIG).stap().vermogen == 0


def test_bijladen_remt_zonneladen_niet():
    assert bijlaadhuis(Modus.NOM, vraag=-3000).stap().vermogen == 2212


# ── Fase ───────────────────────────────────────────────────────────────────


def fasehuis(modus, rest, **kw):
    inst = {"snel_laadvermogen": 4000, "snel_ontlaadvermogen": 4000}
    inst |= {"max_fasestroom": 20} | kw
    h = Huis(modus, **inst)
    h.fase_rest = rest
    return h


def test_genoeg_ruimte():
    assert fasehuis(Modus.SNEL_LADEN, rest=500).stap().vermogen == 4000


def test_fase_begrenst_laden_meteen():
    h = fasehuis(Modus.SNEL_LADEN, rest=2300)
    assert h.stap().vermogen == 2300  # 20 A x 230 V - 2300 W


def test_fase_begrenst_ontladen():
    h = fasehuis(Modus.SNEL_ONTLADEN, rest=-2300)
    assert h.stap().vermogen == -2300


def test_zon_op_de_fase_geeft_ruimte_om_te_laden():
    assert fasehuis(Modus.SNEL_LADEN, rest=-1000).stap().vermogen == 4000


@pytest.mark.parametrize("modus", list(Modus))
@pytest.mark.parametrize("rest", [-4500, -3000, 0, 3000, 4500])
def test_fase_nooit_te_vol_door_de_batterij(modus, rest):
    for handmatig in (-4000, 4000):
        h = fasehuis(modus, rest, handmatig_vermogen=handmatig)
        h.vraag = rest
        for _ in range(10):
            h.stap()
            assert abs(h.fase_rest + h.vermogen) / 230 <= 20


def test_fase_wordt_tijdens_laden_te_vol_en_komt_rustig_terug():
    h = fasehuis(Modus.SNEL_LADEN, rest=0)
    h.stap()
    h.fase_rest = 2600
    h.stap()
    assert h.vermogen == 2000
    h.fase_rest = 0
    h.stap()
    assert h.vermogen == 2200
    h.stappen(20)
    assert h.vermogen == 4000
    assert sum("Fase zit vol" in x for x in h.log) == 1
    assert sum("Weer genoeg ruimte" in x for x in h.log) == 1


def test_bijna_volle_batterij_geeft_geen_fasemelding():
    """27 december 06:13: 4000 W gevraagd, de batterij nam zelf 1750 W."""
    h = fasehuis(Modus.SNEL_LADEN, rest=0)
    h.stappen(3)
    h.vast_vermogen = 1750
    h.fase_rest = 800
    for _ in range(10):
        b = h.stap()
        assert b.vermogen == 3800, "het commando blijft veilig"
        assert b.fase_voorzorg
        assert "fase" not in b.reden
    assert not any("ase" in x for x in h.log)
    h.fase_rest = 3000  # nu is de ruimte echt minder dan hij neemt
    b = h.stap()
    assert b.vermogen <= 1600
    assert not b.fase_voorzorg
    assert sum("Fase zit vol" in x for x in h.log) == 1


def test_wachten_op_een_fasemeting_is_geen_volle_fase():
    """27 december 20:59, na een herstart: 540 W terwijl de fase leeg was."""
    h = fasehuis(Modus.SNEL_LADEN, rest=0, snel_laadvermogen=500)
    h.stap()
    h.inst.snel_laadvermogen = 4000
    h.fase_levend = False  # nog geen meting sinds het laatste commando
    b = h.stap()
    assert b.vermogen == 500, "zonder nieuwe meting niet verhogen"
    assert not b.fase_voorzorg
    assert "fase" not in b.reden
    h.fase_levend = True
    assert h.stap().vermogen == 700
    h.stappen(20)
    assert h.vermogen == 4000
    assert not any("ase" in x for x in h.log)


def test_fasemelding_knippert_niet_rond_de_marge():
    h = fasehuis(Modus.SNEL_LADEN, rest=2000)
    h.stappen(3)
    for w in (2350, 2250, 2350, 2250):
        h.vast_vermogen = w
        h.stap()
    assert sum("ase" in x and "Laden" not in x for x in h.log) == 1


def test_fase_helemaal_vol():
    assert fasehuis(Modus.SNEL_LADEN, rest=4590).stap().vermogen == 0


def test_bevroren_fasemeting_verlaagt_naar_veilig():
    h = fasehuis(Modus.SNEL_LADEN, rest=0, veilig_vermogen=1200)
    h.stappen(2)
    h.fase_levend = False
    h.stappen(11)
    assert h.vermogen == 4000
    b = h.stappen(2)
    assert h.vermogen == 1200
    assert b.problemen
    h.fase_levend = True
    h.stappen(20)
    assert h.vermogen == 4000


def test_zonder_fasemeting_geen_begrenzing():
    assert Huis(Modus.SNEL_LADEN, snel_laadvermogen=4000).stap().vermogen == 4000


# ── RAM en Flash ───────────────────────────────────────────────────────────


def test_start_zet_ram_en_vermogen_in_een_commando():
    h = Huis(vraag=1000)
    h.stap()
    assert h.commandos == [
        {"acMode": 2, "inputLimit": 0, "outputLimit": 753, "smartMode": 1}
    ]


@pytest.mark.parametrize("minuten", [5, 15, 30])
def test_naar_flash_na_wachttijd(minuten):
    h = Huis(Modus.SNEL_LADEN, standby_vertraging=minuten)
    h.stap()
    h.modus = Modus.STANDBY
    h.stap()
    h.stappen(minuten * 12 - 1)
    assert h.velden["smartMode"] == 1
    h.stap()
    assert h.commandos[-1] == {"inputLimit": 0, "outputLimit": 0, "smartMode": 0}
    assert h.flash == 1
    aantal = len(h.commandos)
    h.stappen(500)
    assert len(h.commandos) == aantal, "daarna blijft het stil"


def test_flash_ook_in_nul_op_de_meter():
    h = Huis(vraag=1000)
    h.stappen(3)
    h.vraag = 0
    h.stappen(250)
    assert h.velden["smartMode"] == 0
    assert h.flash == 1


def test_activiteit_begint_wachttijd_opnieuw():
    h = Huis(Modus.SNEL_LADEN)
    h.stap()
    for _ in range(5):
        h.modus = Modus.STANDBY
        h.stappen(150)
        h.modus = Modus.SNEL_LADEN
        h.stap()
    assert h.flash == 0


def test_niet_naar_flash_tijdens_kalibreren():
    h = Huis(Modus.SNEL_LADEN)
    h.stap()
    h.modus = Modus.STANDBY
    h.velden["socStatus"] = 1
    h.stappen(500)
    assert h.flash == 0
    h.velden["socStatus"] = 0
    h.stap()
    assert h.flash == 1


def test_nooit_vermogen_in_flash():
    h = Huis(vraag=1000)
    for vraag in (1000, 0, -1000, 0, 300) * 3:
        h.vraag = vraag
        h.stappen(200)
    for c in h.commandos:
        assert c["smartMode"] == 1 or c["inputLimit"] == c["outputLimit"] == 0


def test_weigert_flash_dan_hooguit_elke_minuut():
    h = Huis(Modus.SNEL_LADEN, standby_vertraging=5)
    h.stap()
    h.modus = Modus.STANDBY
    h.stap()
    h.luistert = False
    h.stappen(60)
    h.stappen(60)
    assert h.flash <= 6


# ── Commando's ─────────────────────────────────────────────────────────────


def test_nooit_twee_limieten_tegelijk():
    h = Huis()
    for modus, vraag in zip(list(Modus) * 4, (900, -900, 0, 2000) * 7, strict=True):
        h.modus, h.vraag = modus, vraag
        h.inst.handmatig_vermogen = vraag
        h.stappen(4)
    for c in h.commandos:
        assert not (c["inputLimit"] and c["outputLimit"])


def test_geen_commando_als_alles_al_goed_staat():
    h = Huis(Modus.SNEL_LADEN)
    h.stappen(50)
    assert len(h.commandos) == 1


def test_stoppen_schakelt_relais_niet():
    h = Huis(Modus.SNEL_LADEN)
    h.stap()
    h.modus = Modus.STANDBY
    h.stap()
    assert "acMode" not in h.commandos[-1]


def test_oud_vermogen_van_iets_anders_wordt_gestopt():
    h = Huis(Modus.STANDBY)
    h.velden |= {"acMode": 1, "inputLimit": 900}
    h.stap()
    assert h.vermogen == 0


def test_niet_uitgevoerd_wordt_herhaald_en_gemeld():
    h = Huis(Modus.SNEL_LADEN)
    h.luistert = False
    h.stappen(3)
    assert h.stap().problemen != []
    assert len(h.commandos) == 4
    h.luistert = True
    h.stappen(2)
    assert h.stap().problemen == []
    assert sum("voert commando's niet uit" in x for x in h.log) == 1


def test_mislukt_commando_telt_niet_als_weigering():
    h = Huis(Modus.SNEL_LADEN)
    h.luistert = False
    for _ in range(6):
        b = h.stap()
        h.regelaar.commando_mislukt()
    assert b.problemen == []


# ── Meelezen ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("modus", list(Modus))
def test_meelezen_stuurt_nooit(modus):
    h = Huis(modus, vraag=1200, handmatig_vermogen=500)
    h.meelezen = True
    h.stappen(300)
    assert h.commandos == []
    assert h.flash == 0


def test_meelezen_rekent_mee_terwijl_iets_anders_stuurt():
    h = Huis(vraag=1200)
    h.meelezen = True
    h.vast_vermogen = -1200
    assert h.stappen(3).vermogen == -1205


# ── Overgangen en instellingen ─────────────────────────────────────────────

VERWACHT = {
    Modus.STANDBY: 0,
    Modus.HANDMATIG: -700,
    Modus.NOM: -1005,
    Modus.ALLEEN_LADEN: 0,
    Modus.ALLEEN_ONTLADEN: -1005,
    Modus.SNEL_LADEN: 2400,
    Modus.SNEL_ONTLADEN: -2400,
}


@pytest.mark.parametrize(("van", "naar"), permutations(Modus, 2))
def test_elke_overgang(van, naar):
    h = Huis(van, vraag=1000, handmatig_vermogen=-700)
    h.stappen(5)
    assert h.vermogen == VERWACHT[van]
    h.modus = naar
    h.stappen(8)
    assert h.vermogen == VERWACHT[naar]
    assert not h.stap().problemen


def test_standaardinstellingen_kloppen():
    assert Instellingen().controleer() is None


@pytest.mark.parametrize(
    ("inst", "fout"),
    [
        ({"laden_stoppen_onder": 350}, True),
        ({"laden_stoppen_onder": 349}, False),
        ({"laden_stoppen_onder": 0}, False),
        ({"ontladen_stoppen_onder": 150}, True),
        ({"ontladen_stoppen_onder": 149}, False),
        ({"ontladen_starten_bij": 90}, True),
    ],
)
def test_tegenstrijdige_instellingen(inst, fout):
    assert bool(Instellingen(**inst).controleer()) is fout


def test_meelezen_telt_een_oude_p1_meting_niet_dubbel():
    h = Huis(vraag=1200)
    h.meelezen = True
    h.vast_vermogen = -1200
    h.stappen(3)
    h.p1_levend = False
    h.vast_vermogen = -2000
    assert h.stap().vermogen == -1205


@pytest.mark.parametrize("modus", [Modus.SNEL_LADEN, Modus.NOM])
def test_trage_fasemeting_geeft_geen_overbelasting(modus):
    h = fasehuis(modus, rest=2300)
    h.vraag = -4000
    h.fase_traag = True
    for _ in range(40):
        h.stap()
        assert h.fase_rest + h.vermogen <= 20 * 230
    assert h.vermogen >= 2000, "de ruimte wordt wel gebruikt"


def test_na_een_start_krijgt_p1_de_tijd():
    h = Huis(vraag=1000)
    h.p1_levend = False
    assert h.stappen(13).problemen == []
    assert h.stap().problemen != []


def test_p1_van_vlak_na_het_commando_telt_niet():
    h = Huis(vraag=1000)
    h.stap()
    h.p1_levend = False
    # Gemeten 1 seconde na het commando, toen de batterij nog op 0 W stond.
    h.p1 = Meting(1000, h.nu + 1)
    assert h.stap().vermogen == -753


# ── Kalibreren ─────────────────────────────────────────────────────────────


def test_tijdens_kalibreren_geen_commandos():
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=800)
    h.stap()
    aantal = len(h.commandos)
    h.velden["socStatus"] = 1
    h.inst.handmatig_vermogen = -600
    b = h.stappen(200, 10)
    assert len(h.commandos) == aantal
    assert h.flash == 0
    assert b.reden.startswith("Kalibreren")
    assert "🔧 Batterij kalibreert, Accupilot stuurt niets" in h.log


def test_kalibreren_meldt_geen_berekende_start():
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=0)
    h.velden["socStatus"] = 1
    h.stap()
    h.inst.handmatig_vermogen = -600
    h.stappen(5)
    assert not [x for x in h.log if "gestart" in x or "gestopt" in x]
    h.velden["socStatus"] = 0
    h.stap()
    assert len([x for x in h.log if "Ontladen gestart met 600 W" in x]) == 1


def test_na_kalibreren_stuurt_hij_weer():
    h = Huis(Modus.HANDMATIG, handmatig_vermogen=800)
    h.velden["socStatus"] = 1
    h.stappen(3)
    assert not h.commandos
    h.velden["socStatus"] = 0
    h.stap()
    assert h.vermogen == 800
    assert h.log.count("🔧 Kalibreren klaar, Accupilot stuurt weer") == 1
