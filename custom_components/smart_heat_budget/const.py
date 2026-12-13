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
# The highest block setpoint the setup screens take
MAXIMUM_SETPOINT = 70
# A screed floor is safe up to this flow; a higher one needs a limit thermostat on the floor
DEFAULT_MAXIMUM_SETPOINT = 45
# Without a control loop update for this long the plan is stale
CONTROL_LOOP_STALL_TIME = timedelta(minutes=2)
MINIMUM_RELATIVE_MODULATION = 0
# A flow temperature older than this many seconds is not used
MAX_BOILER_TEMPERATURE_AGE = 60
# A setup that keeps failing this long becomes a repair issue
SETUP_FAILED_ISSUE_DELAY = timedelta(minutes=5)

# Configuration (set up once)
CONF_MODE = "mode"
CONF_NAME = "name"
CONF_DEVICE = "device"
CONF_MANUFACTURER = "manufacturer"
CONF_MQTT_TOPIC = "mqtt_topic"
CONF_INSIDE_SENSOR_ENTITY_ID = "inside_sensor_entity_id"
CONF_OUTSIDE_SENSOR_ENTITY_ID = "outside_sensor_entity_id"
CONF_HUMIDITY_SENSOR_ENTITY_ID = "humidity_sensor_entity_id"
# The room thermostats whose valves open the floor loops
CONF_ROOMS = "rooms"
# A thermostat whose target follows into the controller's target
CONF_THERMOSTAT = "thermostat"
CONF_MINIMUM_SETPOINT = "minimum_setpoint"
# Follow the block setpoint from how the block burns go
CONF_BLOCK_SETPOINT_AUTO = "block_setpoint_auto"

# Options
CONF_MAXIMUM_SETPOINT = "maximum_setpoint"
CONF_MAXIMUM_RELATIVE_MODULATION = "maximum_relative_modulation"
# Show the room target on an OpenTherm thermostat behind the gateway
CONF_PUSH_SETPOINT_TO_THERMOSTAT = "push_setpoint_to_thermostat"
# Read the boiler and learn, but send it nothing (to run next to another thermostat)
CONF_LEARN_ONLY = "learn_only"
CONF_CALIBRATION_FLAME_TIMEOUT = "calibration_flame_timeout"
CONF_CALIBRATION_PLATEAU_TIMEOUT = "calibration_plateau_timeout"
# The boiler's own wait before relighting; 0 learns it from the burns
CONF_BOILER_ANTI_CYCLING_TIME = "boiler_anti_cycling_time"
CONF_TARGET_TEMPERATURE_STEP = "target_temperature_step"
CONF_SENSOR_MAX_VALUE_AGE = "sensor_max_value_age"
CONF_DEFAULT_HVAC_MODE = "default_hvac_mode"
CONF_CLIMATE_VALVE_OFFSET = "climate_valve_offset"
CONF_VALVE_OPENING_TIME = "valve_opening_time"
CONF_WINDOW_SENSORS = "window_sensors"
CONF_WINDOW_MINIMUM_OPEN_TIME = "window_minimum_open_time"
CONF_KEEP_HEATING_BETWEEN_BLOCKS = "keep_heating_between_blocks"
CONF_HEAT_BUDGET_PERIOD = "heat_budget_period"
CONF_HEAT_BUDGET_MINIMUM_BURN = "heat_budget_minimum_burn"
CONF_HEAT_BUDGET_FORECAST_HOURS = "heat_budget_forecast_hours"
CONF_HEAT_LOSS_COEFFICIENT = "heat_loss_coefficient"
CONF_HEAT_CAPACITY = "heat_capacity"
# Where the learning starts (W/K and kWh/K), e.g. from an earlier controller; 0 starts from the
# default
CONF_INITIAL_HEAT_LOSS = "initial_heat_loss_coefficient"
CONF_INITIAL_HEAT_CAPACITY = "initial_heat_capacity"
CONF_FLOOR_AREA = "floor_area"
CONF_ELECTRIC_POWER_ENTITY_ID = "electric_power_entity_id"
CONF_OUTSIDE_POWER_ENTITY_IDS = "outside_power_entity_ids"
CONF_OUTSIDE_POWER_THRESHOLD = "outside_power_threshold"
CONF_FLOW_WAIT_MINUTES = "flow_wait_minutes"
CONF_HOT_WATER_RELIGHT_MARGIN = "hot_water_relight_margin"
CONF_WEATHER_FORECAST_ENTITY_ID = "weather_forecast_entity_id"
CONF_OUTSIDE_HUMIDITY_ENTITY_ID = "outside_humidity_entity_id"
CONF_COMFORT_SCHEDULE_ENTITY_ID = "comfort_schedule_entity_id"
CONF_SETBACK_TEMPERATURE = "setback_temperature"
CONF_WARM_WEATHER_SHUTDOWN = "warm_weather_shutdown_temperature"
CONF_FROST_PROTECTION_TEMPERATURE = "frost_protection_temperature"
CONF_HOT_WATER_SCHEDULE_ENTITY_ID = "hot_water_schedule_entity_id"
CONF_GAS_METER_ENTITY_ID = "gas_meter_entity_id"
CONF_WATER_METER_ENTITY_ID = "water_meter_entity_id"
CONF_HOT_WATER_COMFORT_TEMPERATURE = "hot_water_comfort_temperature"
CONF_HOT_WATER_ECO_TEMPERATURE = "hot_water_eco_temperature"
CONF_LEGIONELLA_DAY = "legionella_day"
CONF_LEGIONELLA_TIME = "legionella_time"
CONF_PRESENCE_ENTITY_IDS = "presence_entity_ids"
CONF_PROXIMITY_ENTITY_ID = "proximity_entity_id"
CONF_RETURN_DISTANCE = "return_distance"
CONF_WINDOW_DETECTION = "window_detection"
CONF_SCREED_MAXIMUM_TEMPERATURE = "screed_maximum_temperature"
CONF_LAST_SERVICE_DATE = "last_service_date"
CONF_SERVICE_INTERVAL = "service_interval"
CONF_GAS_PRICE = "gas_price"
CONF_CONDENSING_BOILER = "condensing_boiler"
CONF_MINIMUM_CONSUMPTION = "minimum_consumption"
CONF_MAXIMUM_CONSUMPTION = "maximum_consumption"
CONF_GAS_ENERGY_CONTENT = "gas_energy_content"
CONF_AWAY_TEMPERATURE = "away_temperature"
CONF_HOME_TEMPERATURE = "home_temperature"
CONF_SLEEP_TEMPERATURE = "sleep_temperature"
CONF_COMFORT_TEMPERATURE = "comfort_temperature"
CONF_ACTIVITY_TEMPERATURE = "activity_temperature"
LEGIONELLA_OFF = "off"

OPTIONS_DEFAULTS: dict[str, Any] = {
    CONF_MAXIMUM_SETPOINT: DEFAULT_MAXIMUM_SETPOINT,
    CONF_MAXIMUM_RELATIVE_MODULATION: 100,
    CONF_PUSH_SETPOINT_TO_THERMOSTAT: False,
    CONF_LEARN_ONLY: False,
    CONF_BLOCK_SETPOINT_AUTO: True,
    CONF_CALIBRATION_FLAME_TIMEOUT: "00:10:00",
    CONF_CALIBRATION_PLATEAU_TIMEOUT: "00:40:00",
    CONF_BOILER_ANTI_CYCLING_TIME: "00:00:00",
    CONF_TARGET_TEMPERATURE_STEP: 0.5,
    CONF_SENSOR_MAX_VALUE_AGE: "06:00:00",
    CONF_DEFAULT_HVAC_MODE: "heat",
    CONF_CLIMATE_VALVE_OFFSET: 0,
    # How long the valve actuators of the rooms take to open; 0 lights the boiler at once
    CONF_VALVE_OPENING_TIME: "00:00:00",
    CONF_WINDOW_SENSORS: [],
    CONF_WINDOW_MINIMUM_OPEN_TIME: "00:00:15",
    # Leave central heating enabled at a low setpoint between blocks: some combi boilers swing
    # their diverter valve to the cylinder once heating is disabled
    CONF_KEEP_HEATING_BETWEEN_BLOCKS: False,
    CONF_HEAT_BUDGET_PERIOD: 60,
    CONF_HEAT_BUDGET_MINIMUM_BURN: "00:10:00",
    # How far ahead the forecast outdoor temperature counts; slow floors want more
    CONF_HEAT_BUDGET_FORECAST_HOURS: 3,
    # Heat loss of the house in W/K and heat stored in kWh/K; 0 learns them
    CONF_HEAT_LOSS_COEFFICIENT: 0,
    CONF_HEAT_CAPACITY: 0,
    CONF_INITIAL_HEAT_LOSS: 0,
    CONF_INITIAL_HEAT_CAPACITY: 0,
    # Heated floor area in m²: the free heat of people and appliances until the electricity is
    # known; 0 leaves it out
    CONF_FLOOR_AREA: 0,
    CONF_ELECTRIC_POWER_ENTITY_ID: None,
    CONF_OUTSIDE_POWER_ENTITY_IDS: [],
    CONF_OUTSIDE_POWER_THRESHOLD: 0.0,
    # How long a block waits for another room loop when too little water flows; 0 never waits
    CONF_FLOW_WAIT_MINUTES: 45,
    # After a cylinder reheat, heating lights once the flow is this far below the block's
    # setpoint (at least a minute, at most three); 0 lights at once
    CONF_HOT_WATER_RELIGHT_MARGIN: 10,
    CONF_WEATHER_FORECAST_ENTITY_ID: None,
    CONF_OUTSIDE_HUMIDITY_ENTITY_ID: None,
    CONF_COMFORT_SCHEDULE_ENTITY_ID: None,
    CONF_SETBACK_TEMPERATURE: 0.0,
    # 0 keeps central heating on whatever the weather
    CONF_WARM_WEATHER_SHUTDOWN: 0.0,
    CONF_FROST_PROTECTION_TEMPERATURE: 6.0,
    CONF_HOT_WATER_SCHEDULE_ENTITY_ID: None,
    CONF_WATER_METER_ENTITY_ID: None,
    CONF_GAS_METER_ENTITY_ID: None,
    # 0 leaves the hot water temperature to the boiler
    CONF_HOT_WATER_COMFORT_TEMPERATURE: 0.0,
    CONF_HOT_WATER_ECO_TEMPERATURE: 0.0,
    CONF_LEGIONELLA_DAY: LEGIONELLA_OFF,
    CONF_LEGIONELLA_TIME: "03:00:00",
    CONF_PRESENCE_ENTITY_IDS: [],
    CONF_PROXIMITY_ENTITY_ID: None,
    CONF_RETURN_DISTANCE: 0.0,
    CONF_WINDOW_DETECTION: False,
    # Flow water above this for 3 minutes raises a repair issue (0 = off)
    CONF_SCREED_MAXIMUM_TEMPERATURE: 55.0,
    CONF_LAST_SERVICE_DATE: None,
    CONF_SERVICE_INTERVAL: 12,
    CONF_GAS_PRICE: 0.0,
    # Without a flue gas sensor the efficiency of a condensing boiler follows the return water
    CONF_CONDENSING_BOILER: True,
    CONF_MINIMUM_CONSUMPTION: 0,
    CONF_MAXIMUM_CONSUMPTION: 0,
    # Heat from one cubic metre of natural gas in a condensing boiler; propane gives about 24
    CONF_GAS_ENERGY_CONTENT: 10.2,
    CONF_ACTIVITY_TEMPERATURE: 10,
    CONF_AWAY_TEMPERATURE: 16,
    CONF_HOME_TEMPERATURE: 21,
    CONF_SLEEP_TEMPERATURE: 19,
    CONF_COMFORT_TEMPERATURE: 22,
}

# Services
SERVICE_MEASURE_LOOPS = "measure_loops"
SERVICE_RESTORE_FROM_SAT_EXPORT = "restore_from_sat_export"
SERVICE_RESTORE_LEARNING = "restore_learning"
SERVICE_EXPORT_LEARNING = "export_learning"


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
