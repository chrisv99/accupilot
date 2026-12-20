"""Vaste waarden."""

from homeassistant.const import Platform

DOMAIN = "zendure_integratie"
NAAM = "Zendure Integratie"

CONF_IP = "ip_adres"
CONF_P1 = "p1_sensor"
CONF_FASE_STROOM = "fase_stroom_sensor"
CONF_FASE_SPANNING = "fase_spanning_sensor"
CONF_MAX_FASESTROOM = "max_fasestroom"
CONF_START_IMPORT = "start_import"
CONF_START_EXPORT = "start_export"

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]
