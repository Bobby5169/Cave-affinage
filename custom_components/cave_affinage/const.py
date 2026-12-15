from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "cave_affinage"

PLATFORMS: list[Platform] = [
    Platform.CLIMATE,
    Platform.SENSOR,
    Platform.NUMBER,
    Platform.TEXT,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.BUTTON,
]

CONF_NAME = "name"
CONF_TEMP_SENSOR = "temp_sensor"
CONF_HUM_SENSOR = "hum_sensor"

CONF_HEATER_SWITCH = "heater_switch"
CONF_COOLER_SWITCH = "cooler_switch"
CONF_HUMIDIFIER_SWITCH = "humidifier_switch"
CONF_DEHUMIDIFIER_SWITCH = "dehumidifier_switch"
CONF_FAN_SWITCH = "fan_switch"

CONF_TARGET_TEMP = "target_temp"
CONF_TEMP_HYSTERESIS = "temp_hysteresis"
CONF_TARGET_HUM = "target_hum"
CONF_HUM_HYSTERESIS = "hum_hysteresis"
CONF_MIN_CYCLE_SECONDS = "min_cycle_seconds"
CONF_HISTORY_RETENTION_DAYS = "history_retention_days"

DEFAULT_NAME = "Cave d'Affinage"
DEFAULT_TARGET_TEMP = 13.0
DEFAULT_TEMP_HYSTERESIS = 0.5
DEFAULT_TARGET_HUM = 78.0
DEFAULT_HUM_HYSTERESIS = 3.0
DEFAULT_MIN_CYCLE_SECONDS = 180
DEFAULT_HISTORY_RETENTION_DAYS = 90

CHARCUTERIE_TYPES = [
    "saucisson",
    "saucisse_seche",
    "coppa",
    "lonzo",
    "jambon",
    "pancetta",
    "magret",
    "fromage",
    "autre",
]

PREP_METHODS = [
    "Sous vide",
    "Enfouissement (sel / épices)",
    "Saumure",
    "Frottage à sec",
    "Emboussage direct",
    "Autre",
]

CLOSE_ACTIONS = [
    "completed",
    "archived",
    "deleted",
]
