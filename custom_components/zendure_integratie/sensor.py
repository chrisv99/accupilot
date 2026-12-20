"""Sensoren."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import ZendureConfigEntry, ZendureCoordinator
from .entity import ZendureEntity

type Lezer = Callable[[ZendureCoordinator], Any]


@dataclass(frozen=True, kw_only=True)
class Sensor(SensorEntityDescription):
    """Sensor met de functie die zijn waarde bepaalt."""

    lees: Lezer
    attributen: Lezer | None = None


def _r(c: ZendureCoordinator):
    return c.data.rapport


def _vermogen(key: str, name: str, lees: Lezer, icon: str, **kw: Any) -> Sensor:
    return Sensor(
        key=key,
        name=name,
        lees=lees,
        icon=icon,
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        **kw,
    )


def _teller(key: str, name: str, lees: Lezer, icon: str, **kw: Any) -> Sensor:
    return Sensor(
        key=key,
        name=name,
        lees=lees,
        icon=icon,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        **kw,
    )


def _procent(key: str, name: str, lees: Lezer, **kw: Any) -> Sensor:
    return Sensor(
        key=key,
        name=name,
        lees=lees,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        **kw,
    )


def _temperatuur(key: str, name: str, lees: Lezer) -> Sensor:
    return Sensor(
        key=key,
        name=name,
        lees=lees,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    )


def _tekst(key: str, name: str, lees: Lezer, icon: str, **kw: Any) -> Sensor:
    return Sensor(key=key, name=name, lees=lees, icon=icon, **kw)


def _toestand(c: ZendureCoordinator) -> str:
    w = _r(c).vermogen
    return "Opladen" if w > 0 else "Ontladen" if w < 0 else "Standby"


def _celbalans(c: ZendureCoordinator) -> str | None:
    p = _r(c).pack
    if p.max_cel is None or p.min_cel is None:
        return None
    verschil = p.max_cel - p.min_cel
    for grens, tekst in ((2, "Uitstekend"), (5, "Goed"), (8, "Lichte onbalans")):
        if verschil <= grens:
            return tekst
    return "Onbalans"


def _signaal(c: ZendureCoordinator) -> str | None:
    rssi = _r(c).rssi
    if rssi is None:
        return None
    for grens, tekst in ((-60, "Uitstekend"), (-70, "Goed"), (-80, "Zwak")):
        if rssi >= grens:
            return tekst
    return "Slecht"


def _resterend(laden: bool) -> Lezer:
    def lees(c: ZendureCoordinator) -> str | None:
        w = _r(c).vermogen if laden else -_r(c).vermogen
        energie = (c.tellers.benodigd if laden else c.tellers.beschikbaar)(_r(c))
        if w <= 0:
            return "Niet aan het opladen" if laden else "Niet aan het ontladen"
        if energie is None:
            return None
        minuten = int(energie / w * 60000)
        return f"{minuten // 60}u {minuten % 60}m"

    return lees


def _kalibratie(c: ZendureCoordinator) -> datetime | None:
    tijd = c.tellers.laatste_kalibratie
    return None if tijd is None else dt_util.utc_from_timestamp(tijd)


def _kalibratie_dagen(c: ZendureCoordinator) -> int | None:
    tijd = _kalibratie(c)
    if tijd is None:
        return None
    return (dt_util.now().date() - dt_util.as_local(tijd).date()).days


def _opdracht(c: ZendureCoordinator) -> dict[str, Any]:
    if c.lopend is None:
        return {}
    return {
        "vermogen": c.lopend.opdracht.vermogen,
        "tot": dt_util.utc_from_timestamp(c.lopend.eind).isoformat(),
        "reden": c.lopend.reden,
    }


def _pv_naar_huis(c: ZendureCoordinator) -> int:
    r = _r(c)
    return r.naar_huis - r.uit_pack if r.pv_actief else 0


def _pv_naar_batterij(c: ZendureCoordinator) -> int:
    r = _r(c)
    return r.naar_pack - r.van_net if r.pv_actief else 0


def _huisvraag(c: ZendureCoordinator) -> int | None:
    return None if c.data.p1 is None else round(c.data.p1 - _r(c).vermogen)


DIAG = {"entity_category": EntityCategory.DIAGNOSTIC}
PV = {"entity_registry_enabled_default": False}
LAAD, ONTLAAD = "mdi:battery-arrow-down", "mdi:battery-arrow-up"
SOC = SensorDeviceClass.BATTERY

SENSOREN = (
    # Wat doet de batterij
    _procent("laadpercentage", "Laadpercentage", lambda c: _r(c).soc, device_class=SOC),
    _tekst("toestand", "Toestand", _toestand, "mdi:home-battery"),
    _vermogen("vermogen", "Vermogen", lambda c: _r(c).vermogen, "mdi:battery-charging"),
    _vermogen("vermogen_import", "Vermogen import", lambda c: _r(c).naar_pack, LAAD),
    _vermogen("vermogen_export", "Vermogen export", lambda c: _r(c).uit_pack, ONTLAAD),
    _vermogen(
        "vermogen_import_dc",
        "Vermogen import DC",
        lambda c: _r(c).laden_dc,
        LAAD,
        **DIAG,
    ),
    _vermogen(
        "vermogen_export_dc",
        "Vermogen export DC",
        lambda c: _r(c).ontladen_dc,
        ONTLAAD,
        **DIAG,
    ),
    _vermogen(
        "p1_vermogen", "P1-vermogen", lambda c: c.data.p1, "mdi:home-lightning-bolt"
    ),
    _vermogen(
        "huisvraag", "Huisvraag zonder batterij", _huisvraag, "mdi:home-lightning-bolt"
    ),
    # Wat beslist de regeling
    _vermogen(
        "berekend_vermogen",
        "Berekend vermogen",
        lambda c: c.data.besluit.vermogen,
        "mdi:calculator",
        attributen=lambda c: {
            "reden": c.data.besluit.reden,
            "meelezen": not c.sturing,
        },
    ),
    _tekst("reden", "Reden", lambda c: c.data.besluit.reden[:255], "mdi:comment-text"),
    _tekst(
        "laatste_actie",
        "Laatste actie",
        lambda c: c.laatste_actie,
        "mdi:history",
        attributen=lambda c: {
            "tijd": c.laatste_actie_tijd
            and dt_util.utc_from_timestamp(c.laatste_actie_tijd).isoformat()
        },
    ),
    _tekst(
        "opdracht",
        "Opdracht",
        lambda c: c.lopend.opdracht.modus.value if c.lopend else "Geen",
        "mdi:clipboard-text-clock",
        attributen=_opdracht,
    ),
    _vermogen(
        "ingesteld_laadvermogen",
        "Ingesteld laadvermogen",
        lambda c: _r(c).input_limit,
        LAAD,
    ),
    _vermogen(
        "ingesteld_ontlaadvermogen",
        "Ingesteld ontlaadvermogen",
        lambda c: _r(c).output_limit,
        ONTLAAD,
    ),
    # Energie en rendement
    _teller(
        "energie_import", "Energie import", lambda c: c.tellers.energie_import, LAAD
    ),
    _teller(
        "energie_export", "Energie export", lambda c: c.tellers.energie_export, ONTLAAD
    ),
    _teller(
        "geladen_vandaag", "Geladen vandaag", lambda c: c.tellers.import_vandaag, LAAD
    ),
    _teller(
        "ontladen_vandaag",
        "Ontladen vandaag",
        lambda c: c.tellers.export_vandaag,
        ONTLAAD,
    ),
    _procent(
        "rte", "Rendement heen en terug", lambda c: c.tellers.rte, icon="mdi:percent"
    ),
    _procent(
        "rendement_laden",
        "Rendement laden 24 uur",
        lambda c: c.tellers.rendement_laden,
        icon="mdi:speedometer",
    ),
    _procent(
        "rendement_ontladen",
        "Rendement ontladen 24 uur",
        lambda c: c.tellers.rendement_ontladen,
        icon="mdi:speedometer",
    ),
    Sensor(
        key="beschikbare_energie",
        name="Beschikbare energie",
        icon="mdi:lightning-bolt",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        lees=lambda c: c.tellers.beschikbaar(_r(c)),
        attributen=lambda c: {"totale_capaciteit_kwh": _r(c).pack.capaciteit},
    ),
    Sensor(
        key="benodigde_energie",
        name="Benodigde energie",
        icon="mdi:lightning-bolt-outline",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        lees=lambda c: c.tellers.benodigd(_r(c)),
        attributen=lambda c: {"totale_capaciteit_kwh": _r(c).pack.capaciteit},
    ),
    Sensor(
        key="totale_capaciteit",
        name="Totale capaciteit",
        icon="mdi:battery-high",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        lees=lambda c: _r(c).pack.capaciteit,
        **DIAG,
    ),
    _tekst("resterend_laden", "Resterend laden", _resterend(True), "mdi:timer-sand"),
    _tekst(
        "resterend_ontladen", "Resterend ontladen", _resterend(False), "mdi:timer-sand"
    ),
    Sensor(
        key="nul_import_vandaag",
        name="Nul import vandaag",
        icon="mdi:leaf",
        native_unit_of_measurement=UnitOfTime.HOURS,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        lees=lambda c: round(c.tellers.nul_import_vandaag / 3600, 2),
    ),
    # Techniek
    _temperatuur(
        "omvormer_temperatuur",
        "Omvormer temperatuur",
        lambda c: _r(c).omvormer_temperatuur,
    ),
    _temperatuur(
        "batterij_temperatuur", "Batterij temperatuur", lambda c: _r(c).pack.temperatuur
    ),
    Sensor(
        key="batterijspanning",
        name="Batterijspanning",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        lees=lambda c: _r(c).spanning,
        **DIAG,
    ),
    _tekst("celbalans", "Celbalans", _celbalans, "mdi:scale-balance"),
    _tekst(
        "soc_limiet",
        "SOC-limiet",
        lambda c: {
            0: "Normale werking",
            1: "Laadlimiet bereikt",
            2: "Ontlaadlimiet bereikt",
        }.get(_r(c).soc_limiet, "Onbekend"),
        "mdi:battery-lock",
    ),
    _tekst(
        "opslagmodus",
        "Opslagmodus",
        lambda c: {0: "Flash", 1: "RAM"}.get(_r(c).smart_mode, "Onbekend"),
        "mdi:floppy",
    ),
    Sensor(
        key="flash_schrijfacties",
        name="Flash schrijfacties",
        icon="mdi:floppy",
        state_class=SensorStateClass.TOTAL_INCREASING,
        lees=lambda c: c.tellers.flash_totaal,
        **DIAG,
    ),
    Sensor(
        key="relais_vandaag",
        name="Relais vandaag",
        icon="mdi:swap-vertical-bold",
        state_class=SensorStateClass.TOTAL_INCREASING,
        lees=lambda c: c.tellers.relais_vandaag,
    ),
    _tekst(
        "relaisstand",
        "Relaisstand",
        lambda c: {1: "Oplaadstand", 2: "Ontlaadstand"}.get(_r(c).ac_mode, "Onbekend"),
        "mdi:swap-vertical",
        **DIAG,
    ),
    _tekst(
        "kalibreren",
        "Kalibreren",
        lambda c: "Ja" if _r(c).kalibreren else "Nee",
        "mdi:battery-heart-variant",
        **DIAG,
    ),
    Sensor(
        key="laatste_kalibratie",
        name="Laatste kalibratie",
        icon="mdi:battery-sync",
        device_class=SensorDeviceClass.TIMESTAMP,
        lees=_kalibratie,
        **DIAG,
    ),
    Sensor(
        key="laatste_kalibratie_dagen",
        name="Dagen sinds kalibratie",
        icon="mdi:battery-sync",
        native_unit_of_measurement=UnitOfTime.DAYS,
        lees=_kalibratie_dagen,
        **DIAG,
    ),
    _tekst(
        "meldingen",
        "Meldingen",
        lambda c: "Zie Zendure-app" if _r(c).fout else "Geen meldingen",
        "mdi:alert-circle-outline",
    ),
    _tekst("signaalsterkte", "Signaalsterkte", _signaal, "mdi:wifi", **DIAG),
    _vermogen(
        "noodstroom_vermogen",
        "Noodstroom vermogen",
        lambda c: _r(c).noodstroom_vermogen,
        "mdi:power-plug",
    ),
    # Zonnepanelen op de PV-poort van de batterij
    _vermogen(
        "pv_vermogen", "PV-vermogen", lambda c: _r(c).pv, "mdi:solar-power", **PV
    ),
    _vermogen("pv_naar_huis", "PV naar huis", _pv_naar_huis, "mdi:solar-power", **PV),
    _vermogen(
        "pv_naar_batterij",
        "PV naar batterij",
        _pv_naar_batterij,
        "mdi:solar-power",
        **PV,
    ),
    _teller(
        "pv_energie",
        "PV-energie",
        lambda c: c.tellers.energie_pv,
        "mdi:solar-power",
        **PV,
    ),
    _teller(
        "pv_vandaag",
        "PV vandaag",
        lambda c: c.tellers.pv_vandaag,
        "mdi:solar-power",
        **PV,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZendureConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Maak de sensoren."""
    async_add_entities(ZendureSensor(entry.runtime_data, "sensor", s) for s in SENSOREN)


class ZendureSensor(ZendureEntity, SensorEntity):
    """Sensor die zijn waarde uit de laatste meting haalt."""

    entity_description: Sensor

    @property
    def native_value(self) -> Any:
        waarde = self.entity_description.lees(self.coordinator)
        # Niet elke duizendste kWh hoeft in de database.
        return round(waarde, 3) if isinstance(waarde, float) else waarde

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        attributen = self.entity_description.attributen
        return attributen(self.coordinator) if attributen else None
