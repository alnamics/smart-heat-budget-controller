"""Constants of the Smart Heat Budget Controller."""

from __future__ import annotations

from datetime import timedelta
from enum import StrEnum
from typing import Any

DOMAIN = "smart_heat_budget"
NAME = "Smart Heat Budget Controller"

# How the boiler is reached
MODE_SERIAL = "serial"
MODE_MQTT_OPENTHERM = "mqtt_opentherm"
MODE_MQTT_EMS = "mqtt_ems"
MODE_ESPHOME = "esphome"
MODE_SWITCH = "switch"
MODE_FAKE = "fake"

# The boiler's flow counts as at its setpoint within this many kelvin
BOILER_DEADBAND = 2
# A setpoint at or below this switches the boiler's heating off
MINIMUM_SETPOINT = 10
# A screed floor is safe up to this flow; a higher one needs a limit thermostat on the floor
DEFAULT_MAXIMUM_SETPOINT = 45
# Without a control loop update for this long the plan is stale
CONTROL_LOOP_STALL_TIME = timedelta(minutes=2)
MINIMUM_RELATIVE_MODULATION = 0
# A flow temperature older than this many seconds is not used
MAX_BOILER_TEMPERATURE_AGE = 60

# Configuration
CONF_MODE = "mode"
CONF_NAME = "name"
CONF_DEVICE = "device"
CONF_MANUFACTURER = "manufacturer"
CONF_MQTT_TOPIC = "mqtt_topic"
CONF_MINIMUM_SETPOINT = "minimum_setpoint"
CONF_MAXIMUM_SETPOINT = "maximum_setpoint"
# Show the room target on an OpenTherm thermostat behind the gateway
CONF_PUSH_SETPOINT_TO_THERMOSTAT = "push_setpoint_to_thermostat"
# Read the boiler and learn, but send it nothing (to run next to another thermostat)
CONF_LEARN_ONLY = "learn_only"
CONF_CALIBRATION_FLAME_TIMEOUT = "calibration_flame_timeout"
CONF_CALIBRATION_PLATEAU_TIMEOUT = "calibration_plateau_timeout"
# The boiler's own wait before relighting; 0 keeps the default stuck-off timeout
CONF_BOILER_ANTI_CYCLING_TIME = "boiler_anti_cycling_time"

OPTIONS_DEFAULTS: dict[str, Any] = {
    CONF_MAXIMUM_SETPOINT: DEFAULT_MAXIMUM_SETPOINT,
    CONF_PUSH_SETPOINT_TO_THERMOSTAT: False,
    CONF_LEARN_ONLY: False,
    CONF_CALIBRATION_FLAME_TIMEOUT: "00:10:00",
    CONF_CALIBRATION_PLATEAU_TIMEOUT: "00:40:00",
    CONF_BOILER_ANTI_CYCLING_TIME: "00:00:00",
}


class BlockStatus(StrEnum):
    """Whether the heat budget burns a block right now."""

    ON = "on"
    OFF = "off"


class FlameStatus(StrEnum):
    HEALTHY = "healthy"
    IDLE_OK = "idle_ok"
    STUCK_ON = "stuck_on"
    STUCK_OFF = "stuck_off"
    BLOCK_SHORT = "block_short"
    SHORT_CYCLING = "short_cycling"
    INSUFFICIENT_DATA = "insufficient_data"


class BoilerStatus(StrEnum):
    HOT_WATER = "hot_water"
    PREHEATING = "preheating"
    HEATING_UP = "heating_up"
    AT_SETPOINT = "at_setpoint"
    COOLING_DOWN = "cooling_down"
    ANTI_CYCLING = "anti_cycling"
    NEAR_SETPOINT = "near_setpoint"
    PUMP_STARTING = "pump_starting"
    WAITING_FOR_FLAME = "waiting_for_flame"
    BELOW_SETPOINT = "below_setpoint"
    OVERSHOOT_HANDLING = "overshoot_handling"
    OVERSHOOT_STABILIZED = "overshoot_stabilized"

    IDLE = "idle"
    INSUFFICIENT_DATA = "insufficient_data"
