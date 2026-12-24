"""The thermostat: one control path through the heat budget.

Each control step the heat budget learns from what the boiler gave and the room did, and decides
whether a block burns. A block runs the boiler at its minimum power, at the setpoint found by the
calibration; between blocks the heating is off. When the house needs more than the minimum power
for a while, the boiler modulates at the maximum setpoint with its modulation capped to the
need. Around that sit the protections the floor and the boiler need: waiting for a room loop to
open before an ignition, holding a relight right after a cylinder reheat, keeping the heating
enabled between blocks for boilers that would swing their diverter valve, frost protection,
warm weather shutdown, and the monitors.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from time import monotonic
from typing import TYPE_CHECKING, Any, override

from homeassistant.components import persistent_notification, sensor, weather
from homeassistant.components.climate import (
    ATTR_PRESET_MODE,
    PRESET_ACTIVITY,
    PRESET_AWAY,
    PRESET_COMFORT,
    PRESET_HOME,
    PRESET_NONE,
    PRESET_SLEEP,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import (
    ATTR_TEMPERATURE,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CoreState,
    Event,
    EventStateChangedData,
    HassJob,
    HomeAssistant,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity import EntityPlatformState
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from . import readings
from .block_setpoint import BlockSetpointTuner
from .boiler_diagnostics import BoilerDiagnostics
from .boiler_stats import BoilerStats
from .const import (
    CONF_ACTIVITY_TEMPERATURE,
    CONF_AWAY_TEMPERATURE,
    CONF_BLOCK_SETPOINT_AUTO,
    CONF_BOILER_ANTI_CYCLING_TIME,
    CONF_CLIMATE_VALVE_OFFSET,
    CONF_COMFORT_SCHEDULE_ENTITY_ID,
    CONF_COMFORT_TEMPERATURE,
    CONF_CONDENSING_BOILER,
    CONF_DEFAULT_HVAC_MODE,
    CONF_ELECTRIC_POWER_ENTITY_ID,
    CONF_FLOOR_AREA,
    CONF_FLOW_WAIT_MINUTES,
    CONF_FROST_PROTECTION_TEMPERATURE,
    CONF_GAS_ENERGY_CONTENT,
    CONF_GAS_METER_ENTITY_ID,
    CONF_GAS_PRICE,
    CONF_HEAT_BUDGET_FORECAST_HOURS,
    CONF_HEAT_BUDGET_MINIMUM_BURN,
    CONF_HEAT_BUDGET_PERIOD,
    CONF_HEAT_CAPACITY,
    CONF_HEAT_LOSS_COEFFICIENT,
    CONF_HOME_TEMPERATURE,
    CONF_HOT_WATER_COMFORT_TEMPERATURE,
    CONF_HOT_WATER_ECO_TEMPERATURE,
    CONF_HOT_WATER_RELIGHT_MARGIN,
    CONF_HOT_WATER_SCHEDULE_ENTITY_ID,
    CONF_HUMIDITY_SENSOR_ENTITY_ID,
    CONF_INITIAL_HEAT_CAPACITY,
    CONF_INITIAL_HEAT_LOSS,
    CONF_INSIDE_SENSOR_ENTITY_ID,
    CONF_KEEP_HEATING_BETWEEN_BLOCKS,
    CONF_LAST_SERVICE_DATE,
    CONF_LEGIONELLA_DAY,
    CONF_LEGIONELLA_TIME,
    CONF_MAXIMUM_CONSUMPTION,
    CONF_MAXIMUM_RELATIVE_MODULATION,
    CONF_MINIMUM_CONSUMPTION,
    CONF_MINIMUM_SETPOINT,
    CONF_OUTSIDE_HUMIDITY_ENTITY_ID,
    CONF_OUTSIDE_POWER_ENTITY_IDS,
    CONF_OUTSIDE_POWER_THRESHOLD,
    CONF_OUTSIDE_SENSOR_ENTITY_ID,
    CONF_PRESENCE_ENTITY_IDS,
    CONF_PROXIMITY_ENTITY_ID,
    CONF_PUSH_SETPOINT_TO_THERMOSTAT,
    CONF_RETURN_DISTANCE,
    CONF_ROOMS,
    CONF_SCREED_MAXIMUM_TEMPERATURE,
    CONF_SENSOR_MAX_VALUE_AGE,
    CONF_SERVICE_INTERVAL,
    CONF_SETBACK_TEMPERATURE,
    CONF_SLEEP_TEMPERATURE,
    CONF_TARGET_TEMPERATURE_STEP,
    CONF_THERMOSTAT,
    CONF_VALVE_OPENING_TIME,
    CONF_WARM_WEATHER_SHUTDOWN,
    CONF_WATER_METER_ENTITY_ID,
    CONF_WEATHER_FORECAST_ENTITY_ID,
    CONF_WINDOW_DETECTION,
    CONF_WINDOW_MINIMUM_OPEN_TIME,
    CONTROL_LOOP_STALL_TIME,
    DOMAIN,
    LEGIONELLA_OFF,
    MINIMUM_RELATIVE_MODULATION,
    MINIMUM_SETPOINT,
    OPTIONS_DEFAULTS,
    BlockStatus,
)
from .coordinator import BoilerCoordinator, DeviceState
from .efficiency import EfficiencyTracker, fuel_for
from .entity import BoilerEntity
from .flame import BlockState
from .flow_guard import FlowGuard, LoopTracker
from .gas_meter import GasMeterCalibration, ManualGasReadings
from .heat_budget import FREE_HEAT_W_PER_M2, HeatBudget, HeatBudgetInputs, sun_factor
from .helpers import convert_time_str_to_seconds, float_value, is_state_stale, state_age_seconds
from .hot_water_schedule import HotWaterPlan, HotWaterSchedule
from .learning_backup import async_export_learning
from .loop_measurement import (
    LoopMeasurement,
    async_load_interrupted,
    async_restore_interrupted,
    loop_measurement_store,
)
from .loop_monitor import LoopMonitor, RoomReading, estimate_water_flow
from .manufacturers.geminox import Geminox
from .modulation_scale import ModulationScale
from .mould import MouldRisk, airing_advice
from .plan_accuracy import PlanAccuracy
from .presence import Occupancy, PresenceTracker, is_home
from .rooms import SENSOR_TEMPERATURE_ID, wants_heat
from .warm_weather import WarmWeatherShutdown
from .window_detection import TemperatureDropDetector

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Coroutine

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import State
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import HeatBudgetConfigEntry

ATTR_SETPOINT = "setpoint"
ATTR_PRE_CUSTOM_TEMPERATURE = "pre_custom_temperature"
ATTR_PRE_ACTIVITY_TEMPERATURE = "pre_activity_temperature"

# How long the last control setpoint is refreshed while inputs are missing,
# before the boiler goes back to the room thermostat
INPUTS_MISSING_GRACE_PERIOD = timedelta(minutes=10)
# The block's flame goes out within seconds of the off setpoint reaching the boiler
KEEP_HEATING_FLAME_GRACE_SECONDS = 90
# A boiler that lit against the off setpoint gets heating disabled between blocks again
KEEP_HEATING_SUSPEND_SECONDS = 3600
# A boiler raises the off setpoint to its own minimum and lights once the water cools to it,
# so heating is released for the rest of the pause this close above that minimum
KEEP_HEATING_RELEASE_MARGIN = 1.0
# A flame in the pause is judged after this long; a hot water burn the boiler does not flag
# has by then heated the water well above any heating setpoint
KEEP_HEATING_FLAME_JUDGE_SECONDS = 60
# The block's burn may run on this long into the pause before heating is disabled to end it
KEEP_HEATING_CARRIED_BURN_SECONDS = 600
# The flow and return only settle a few minutes into a burn, the flue gas a few more
SETTLED_BURN_SECONDS = 180
DIAGNOSTIC_BURN_SECONDS = 600
# After hot water the flow sensor still reads the hot water temperature for a while
AFTER_HOT_WATER_SECONDS = 300
# Right after a cylinder reheat the heat exchanger is still hot: lit at once for heating, the
# ignition power lifts the flow some 10 K within seconds and the boiler cuts out above the
# setpoint, then waits its anti-cycling time. The block holds the setpoint down while the pump
# carries that heat into the floor, at least a minute and until the flow is the relight margin
# below the block's setpoint, at most three minutes
HOT_WATER_RELIGHT_MINIMUM_SECONDS = 60
HOT_WATER_RELIGHT_MAXIMUM_SECONDS = 180
# A flame this long after the reheat is a heating burn already under way; it is not stopped
HOT_WATER_TAIL_SECONDS = 15
# The flue gas of a clean heat exchanger is only judged this close to the minimum power
NEAR_MINIMUM_POWER_SHARE = 0.15
# While the boiler modulates, its modulation is capped this much above the share the need asks
MODULATION_MARGIN = 10
# A warm weather average older than this is not continued after a restart
WARM_WEATHER_RESTORE_AGE = timedelta(hours=6)
DISTANCE_TO_KM = {"m": 0.001, "km": 1.0, "mi": 1.609344, "ft": 0.0003048, "yd": 0.0009144}
# A forecast hour counts for a moment this close to it
FORECAST_MATCH_SECONDS = 3600
# How long the last outside reading stands in for a missing one
OUTSIDE_HOLD = timedelta(hours=6)
# Frost protection while switched off: the flow it heats with, and the rise that ends it
FROST_PROTECTION_SETPOINT = 30.0
FROST_PROTECTION_HYSTERESIS = 1.0
# Without a known minimum power the budget counts in units of this many kW
FALLBACK_MINIMUM_POWER = 5.0

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    _hass: HomeAssistant,
    config_entry: HeatBudgetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the thermostat the setup created."""
    async_add_entities([config_entry.runtime_data.climate])


@dataclass
class ClimateExtraStoredData(ExtraStoredData):
    hvac_mode: str | None
    target_temperature: float | None
    preset_mode: str | None
    pre_custom_temperature: float | None

    @override
    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ClimateExtraStoredData:
        return cls(
            data.get("hvac_mode"),
            data.get("target_temperature"),
            data.get("preset_mode"),
            data.get("pre_custom_temperature"),
        )


class HeatBudgetClimate(BoilerEntity, ClimateEntity, RestoreEntity):
    # These change on nearly every write and would give each recorder row its own attributes
    _unrecorded_attributes = frozenset(
        {
            "boiler_flame_timing",
            "mould_risk",
            "flow_guard_sets",
            "flow_guard_waits",
            "flow_guard_ignition_rise",
            "airing",
            "boiler_temperature_cold",
            "boiler_temperature_derivative",
            "error",
            "heat_need_kw",
            "heat_credit_kwh",
            "heat_block_minutes",
            "flue_return_gap",
            "outside_temperature_mean",
            "plan_accuracy",
            "gas_meter",
            "gas_meter_manual",
            "loop_measurement_step",
        }
    )

    def __init__(
        self, coordinator: BoilerCoordinator, config_entry: ConfigEntry, unit: str
    ) -> None:
        super().__init__(coordinator, config_entry)

        data = config_entry.data
        options = {**OPTIONS_DEFAULTS, **config_entry.options}

        self.thermostat: str | None = data.get(CONF_THERMOSTAT)
        self.inside_sensor_entity_id: str = data[CONF_INSIDE_SENSOR_ENTITY_ID]
        self.humidity_sensor_entity_id: str | None = data.get(CONF_HUMIDITY_SENSOR_ENTITY_ID)
        outside = data[CONF_OUTSIDE_SENSOR_ENTITY_ID]
        self.outside_sensor_entities: list[str] = [outside] if isinstance(outside, str) else outside
        self._rooms: list[str] = list(data.get(CONF_ROOMS) or [])

        self._presets: dict[str, float] = {
            PRESET_ACTIVITY: float(options[CONF_ACTIVITY_TEMPERATURE]),
            PRESET_AWAY: float(options[CONF_AWAY_TEMPERATURE]),
            PRESET_HOME: float(options[CONF_HOME_TEMPERATURE]),
            PRESET_SLEEP: float(options[CONF_SLEEP_TEMPERATURE]),
            PRESET_COMFORT: float(options[CONF_COMFORT_TEMPERATURE]),
        }

        self._sensors: list[str] = []
        self._setpoint: float | None = None
        self._last_boiler_temperature: float | None = None
        self._window_sensor_handle: asyncio.Task[None] | None = None
        self._pre_custom_temperature: float | None = None
        self._pre_activity_temperature: float | None = None

        self._attr_name = None
        self._attr_unique_id = config_entry.entry_id
        self._attr_native_temperature_unit = unit
        self._attr_hvac_mode = None
        self._attr_preset_mode = PRESET_NONE
        self._attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
        self._attr_preset_modes = [PRESET_NONE, *self._presets.keys()]
        self._attr_target_temperature_step = float(options[CONF_TARGET_TEMPERATURE_STEP])
        self._attr_supported_features = (
            ClimateEntityFeature.TARGET_TEMPERATURE
            | ClimateEntityFeature.PRESET_MODE
            | ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
        )

        self._control_heating_loop_unsub: Callable[[], None] | None = None
        self._sensor_stale_unsub: Callable[[], None] | None = None
        self._last_control_at = dt_util.utcnow()
        self._inputs_missing_since: datetime | None = None
        self._inputs_missing_released = False
        self._valves_open = True
        # The last outside reading, kept through an outage
        self._last_outside: tuple[float, datetime] | None = None
        self._outside_source: str | None = None
        self.control_paused = False
        self.calibration: asyncio.Task[None] | None = None
        self._control_lock = asyncio.Lock()
        self._state_listeners: list[Callable[[], None]] = []
        self._failed_monitors: set[str] = set()

        self._push_setpoint_to_thermostat = bool(options[CONF_PUSH_SETPOINT_TO_THERMOSTAT])
        self._climate_valve_offset = float(options[CONF_CLIMATE_VALVE_OFFSET])
        self._maximum_relative_modulation = int(options[CONF_MAXIMUM_RELATIVE_MODULATION])
        self._sensor_max_value_age = convert_time_str_to_seconds(options[CONF_SENSOR_MAX_VALUE_AGE])
        self._default_hvac_mode = HVACMode(options[CONF_DEFAULT_HVAC_MODE])
        self._window_minimum_open_time = convert_time_str_to_seconds(
            options[CONF_WINDOW_MINIMUM_OPEN_TIME]
        )

        # Thermal actuators take minutes to open, so the boiler waits for them before lighting
        self._valve_opening_time = convert_time_str_to_seconds(options[CONF_VALVE_OPENING_TIME])
        self._valves_opening_since: dict[str, float] = {}
        self._valve_wait_logged = False

        # Some combi boilers swing their diverter valve to hot water once heating is disabled,
        # so the pump overrun pulls the cylinder heat into the floor
        self._keep_heating_between_blocks = bool(options[CONF_KEEP_HEATING_BETWEEN_BLOCKS])
        self._pause_since: float | None = None
        self._keep_heating_suspended_until: float | None = None
        self._kept_on_flame_since: float | None = None
        self._kept_on_released = False
        # The block's burn still running when the pause began
        self._kept_on_carried_burn = False

        # The heat budget doses the burner in blocks of one period
        anti_cycling = convert_time_str_to_seconds(options[CONF_BOILER_ANTI_CYCLING_TIME])
        # Without a configured wait the budget learns it from the boiler's relights
        self._anti_cycling_configured = anti_cycling > 0
        self.heat_budget = HeatBudget(
            period_seconds=int(options[CONF_HEAT_BUDGET_PERIOD]) * 60,
            minimum_burn_seconds=convert_time_str_to_seconds(
                options[CONF_HEAT_BUDGET_MINIMUM_BURN]
            ),
            minimum_off_seconds=anti_cycling or 600,
            heat_loss_kw_per_k=float(options[CONF_HEAT_LOSS_COEFFICIENT] or 0) / 1000 or None,
            heat_capacity_kwh_per_k=float(options[CONF_HEAT_CAPACITY] or 0) or None,
            free_heat_kw=float(options[CONF_FLOOR_AREA] or 0) * FREE_HEAT_W_PER_M2 / 1000,
            initial_heat_loss_kw_per_k=float(options[CONF_INITIAL_HEAT_LOSS] or 0) / 1000 or None,
            initial_heat_capacity_kwh_per_k=float(options[CONF_INITIAL_HEAT_CAPACITY] or 0) or None,
        )
        self._budget_overloaded = False
        self._block_status: BlockStatus = BlockStatus.OFF

        # The house's electricity, without the loads outside it, is the budget's free heat
        self._electric_power_entity_id: str | None = options[CONF_ELECTRIC_POWER_ENTITY_ID] or None
        self._outside_power_entity_ids: list[str] = list(
            options[CONF_OUTSIDE_POWER_ENTITY_IDS] or []
        )
        self._outside_power_threshold = float(options[CONF_OUTSIDE_POWER_THRESHOLD] or 0)
        self._weather_forecast_entity_id: str | None = (
            options[CONF_WEATHER_FORECAST_ENTITY_ID] or None
        )
        self._outside_humidity_entity_id: str | None = (
            options[CONF_OUTSIDE_HUMIDITY_ENTITY_ID] or None
        )
        self._weather_forecast: list[readings.ForecastHour] = []
        # A screed floor passes the heat on over hours, so the forecast counts that far ahead
        self._forecast_hours = float(options[CONF_HEAT_BUDGET_FORECAST_HOURS])
        self._comfort_schedule_entity_id: str | None = (
            options[CONF_COMFORT_SCHEDULE_ENTITY_ID] or None
        )
        self._setback_temperature = float(options[CONF_SETBACK_TEMPERATURE] or 0)
        self._minimum_consumption = float(options[CONF_MINIMUM_CONSUMPTION] or 0)
        self._maximum_consumption = float(options[CONF_MAXIMUM_CONSUMPTION] or 0)
        self._gas_energy_content = float(
            options[CONF_GAS_ENERGY_CONTENT] or OPTIONS_DEFAULTS[CONF_GAS_ENERGY_CONTENT]
        )

        # Running totals, loop watching and boiler diagnostics
        self.boiler_stats = BoilerStats()
        self.mould = MouldRisk()
        self.airing: dict[str, Any] | None = None
        self.boiler_diagnostics: BoilerDiagnostics | None = None
        self.loop_monitor = LoopMonitor(self._rooms) if self._rooms else None
        self._heating_stopped_at: float | None = None
        self._heating_started_at: float | None = None
        self._last_block_status: BlockStatus | None = None
        self._last_device_active: bool | None = None
        self._modulation_scale = ModulationScale()
        self._flow_sample: float | None = None
        self._last_water_flow: float | None = None
        self._water_flow_details: dict[str, float | None] = {
            "heat_output_kw": None,
            "flow_return_difference": None,
        }
        self._hot_water_ended_at: float | None = None
        self._last_hot_water_active = False
        # When the block began holding its ignition back after a cylinder reheat
        self._relight_hold_since: float | None = None
        self._relight_hot_water_seen = False
        # Learns which open room valves let too little water through for an ignition
        self.flow_guard = FlowGuard(float(options[CONF_FLOW_WAIT_MINUTES]) * 60)
        self._relight_margin = float(options[CONF_HOT_WATER_RELIGHT_MARGIN])
        # Room valves count as open only once they have had their time to open
        self._loops = LoopTracker(self._valve_opening_time)
        self._flow_waiting = False
        self._flow_holding_on = False
        # The block setpoint, kept just above the flow the boiler settles at on minimum power
        self._block_setpoint_auto = bool(options[CONF_BLOCK_SETPOINT_AUTO])
        self.block_setpoint = BlockSetpointTuner(coordinator.minimum_setpoint, started=monotonic())
        # The plan against the heat given, per day, and a real gas meter's check of the power
        self.plan_accuracy = PlanAccuracy()
        self.gas_meter = GasMeterCalibration()
        self.gas_readings = ManualGasReadings()
        self._gas_meter_entity_id: str | None = options[CONF_GAS_METER_ENTITY_ID] or None
        self._init_extras(coordinator, options)

    def _init_extras(self, coordinator: BoilerCoordinator, options: dict[str, Any]) -> None:
        """Set up warm weather shutdown, hot water, presence, window and service settings."""
        # While switched off, a room this cold is heated anyway (0 turns it off)
        self._frost_temperature = float(options[CONF_FROST_PROTECTION_TEMPERATURE] or 0)
        self._frost_active = False

        threshold = float(options[CONF_WARM_WEATHER_SHUTDOWN] or 0)
        self.warm_weather = WarmWeatherShutdown(threshold) if threshold > 0 else None
        self._warm_weather_was_active = False

        self._hot_water_schedule_entity_id: str | None = (
            options[CONF_HOT_WATER_SCHEDULE_ENTITY_ID] or None
        )
        self._water_meter_entity_id: str | None = options[CONF_WATER_METER_ENTITY_ID] or None
        self.hot_water_schedule: HotWaterSchedule | None = None
        comfort = float(options[CONF_HOT_WATER_COMFORT_TEMPERATURE] or 0)
        if comfort > 0 and coordinator.supports_hot_water_setpoint_management:
            day = str(options[CONF_LEGIONELLA_DAY] or LEGIONELLA_OFF)
            eco = float(options[CONF_HOT_WATER_ECO_TEMPERATURE] or 0)
            self.hot_water_schedule = HotWaterSchedule(
                HotWaterPlan(
                    comfort_temperature=comfort,
                    eco_temperature=eco or None,
                    legionella_weekday=None if day == LEGIONELLA_OFF else int(day),
                    legionella_start_seconds=convert_time_str_to_seconds(
                        options[CONF_LEGIONELLA_TIME] or "03:00:00"
                    ),
                )
            )
        self._hot_water_setpoint_sent: float | None = None

        self._presence_entity_ids = list(options[CONF_PRESENCE_ENTITY_IDS] or [])
        self._proximity_entity_id: str | None = options[CONF_PROXIMITY_ENTITY_ID] or None
        self.presence = (
            PresenceTracker(float(options[CONF_RETURN_DISTANCE] or 0))
            if self._presence_entity_ids
            else None
        )
        self._presence_previous_preset: str | None = None

        self.window_detector = TemperatureDropDetector() if options[CONF_WINDOW_DETECTION] else None
        self._window_detected = False

        self.efficiency = EfficiencyTracker(
            fuel_for(self._gas_energy_content), condensing=bool(options[CONF_CONDENSING_BOILER])
        )
        self._gas_price = float(options[CONF_GAS_PRICE] or 0)
        screed = float(options[CONF_SCREED_MAXIMUM_TEMPERATURE] or 0)
        self._screed_limit = screed if screed > 0 else None
        service = options[CONF_LAST_SERVICE_DATE]
        self._last_service = dt_util.parse_date(str(service)) if service else None
        self._service_interval = int(options[CONF_SERVICE_INTERVAL] or 12)

        self.loop_measurement: LoopMeasurement | None = None
        self._loop_measurement_task: asyncio.Task[None] | None = None
        self._loop_measurement_result: dict[str, Any] | None = None
        self._interrupted_rooms: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------ lifecycle

    def async_track_coordinator_data(self) -> None:
        """Run the control loop when the boiler's flow temperature changes."""
        if (
            self._coordinator.boiler_temperature is not None
            and self._last_boiler_temperature == self._coordinator.boiler_temperature
        ):
            return

        self.schedule_control_heating_loop()
        self._last_boiler_temperature = self._coordinator.boiler_temperature

    @override
    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        await self._restore_previous_state_or_set_defaults()
        self.async_on_remove(async_at_started(self.hass, self._async_started))

        entry_id = self._config_entry.entry_id
        await self.boiler_stats.async_initialize(self.hass, entry_id)
        await self.mould.async_initialize(self.hass, entry_id, dt_util.utcnow().timestamp())
        self.boiler_diagnostics = BoilerDiagnostics(
            self.hass,
            entry_id,
            self._config_entry.title,
            underfloor=True,
            screed_limit=self._screed_limit,
            last_service=self._last_service,
            service_interval_months=self._service_interval,
        )
        await self.boiler_diagnostics.async_initialize()
        await self.heat_budget.async_initialize(self.hass, entry_id)

        if self._weather_forecast_entity_id is not None:
            self.async_on_remove(
                async_track_time_interval(
                    self.hass, self._async_refresh_weather_forecast, timedelta(minutes=30)
                )
            )
            self.hass.async_create_task(
                self._async_refresh_weather_forecast(), f"{DOMAIN}_weather_forecast"
            )
        await self._coordinator.async_initialize_flame(entry_id)
        await self._coordinator.async_added_to_hass()

        # A release sent while the gateway was unreachable is lost,
        # and the gateway keeps the override until told otherwise
        if self.hvac_mode != HVACMode.HEAT:
            await self._coordinator.async_release_control()

    @callback
    def async_add_state_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call the listener every time this entity writes its state."""
        self._state_listeners.append(listener)
        return lambda: self._state_listeners.remove(listener)

    @override
    @callback
    def _async_write_ha_state(self) -> None:
        self._async_update_sensor_values()

        if self.hvac_mode == HVACMode.OFF:
            self._attr_hvac_action = HVACAction.HEATING if self._frost_active else HVACAction.OFF
        elif not self._coordinator.device_active or self._heating_is_kept_on:
            # Heating left enabled through a pause is not heating the house
            self._attr_hvac_action = HVACAction.IDLE
        else:
            self._attr_hvac_action = HVACAction.HEATING

        self._attr_extra_state_attributes = self.compute_extra_state_attributes()
        super()._async_write_ha_state()

        for listener in list(self._state_listeners):
            listener()

        if self._sensor_stale_unsub is not None:
            self._sensor_stale_unsub()
            self._sensor_stale_unsub = None

        if self._platform_state is not EntityPlatformState.ADDED or self._sensor_max_value_age <= 0:
            return

        # A sensor that stops reporting fires no state change, so the write comes back by itself
        ages = [
            state_age_seconds(state)
            for entity_id in (
                self.inside_sensor_entity_id,
                self.humidity_sensor_entity_id,
                *self.outside_sensor_entities,
            )
            if entity_id is not None
            and (state := self.hass.states.get(entity_id)) is not None
            and not is_state_stale(state, self._sensor_max_value_age)
        ]
        if ages:
            self._sensor_stale_unsub = async_call_later(
                self.hass,
                self._sensor_max_value_age - max(ages) + 1,
                HassJob(callback(lambda _now: self.async_write_ha_state())),
            )

    @override
    async def async_will_remove_from_hass(self) -> None:
        if self._control_heating_loop_unsub is not None:
            self._control_heating_loop_unsub()
            self._control_heating_loop_unsub = None

        if self._sensor_stale_unsub is not None:
            self._sensor_stale_unsub()
            self._sensor_stale_unsub = None

        if self._window_sensor_handle is not None:
            self._window_sensor_handle.cancel()
            self._window_sensor_handle = None

        if self._loop_measurement_task is not None:
            if self.loop_measurement is not None:
                self.loop_measurement.abandoned = True
            self._loop_measurement_task.cancel()
            self._loop_measurement_task = None

    async def _async_started(self, _hass: HomeAssistant) -> None:
        await self._async_run_guarded(
            "loop measurement restore", self._async_restore_interrupted_measurement
        )
        await self._register_event_listeners()
        await self.async_control_heating_loop()

    async def _register_event_listeners(self) -> None:
        self.async_on_remove(
            async_track_time_interval(
                self.hass, self.schedule_control_heating_loop, timedelta(seconds=30)
            )
        )
        self.async_on_remove(self.coordinator.async_add_listener(self.async_track_coordinator_data))
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self.inside_sensor_entity_id], self._async_inside_sensor_changed
            )
        )
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, self.outside_sensor_entities, self._async_outside_entity_changed
            )
        )
        if self.thermostat is not None:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, self.thermostat, self._async_thermostat_changed
                )
            )
        if self.humidity_sensor_entity_id is not None:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [self.humidity_sensor_entity_id], self._async_inside_sensor_changed
                )
            )

        # The flow guard follows every valve change, so a thermostat switching each minute is
        # never taken for an open loop
        now = monotonic()
        for entity_id in self._rooms:
            self._loops.seen(
                entity_id,
                open_=self._wants_heat(self.hass.states.get(entity_id)),
                now=now,
                settled=True,
            )
        self.async_on_remove(
            async_track_state_change_event(self.hass, self._rooms, self._async_room_changed)
        )

        if self._valve_opening_time > 0:
            # Valves already asking for heat at startup have had their time to open
            opened = monotonic() - self._valve_opening_time
            for entity_id in self._rooms:
                if self._wants_heat(self.hass.states.get(entity_id)):
                    self._valves_opening_since[entity_id] = opened

        for entity_id in self._rooms:
            state = self.hass.states.get(entity_id)
            if state is not None and (sensor_id := state.attributes.get(SENSOR_TEMPERATURE_ID)):
                self.async_track_sensor_temperature(sensor_id)

    async def _restore_previous_state_or_set_defaults(self) -> None:
        old_state = await self.async_get_last_state()
        extra_data = await self.async_get_last_extra_data()

        if extra_data is not None:
            restored = ClimateExtraStoredData.from_dict(extra_data.as_dict())
            if restored.hvac_mode in self.hvac_modes:
                self._attr_hvac_mode = HVACMode(restored.hvac_mode)
            if restored.target_temperature is not None:
                self._attr_native_target_temperature = float(restored.target_temperature)
            if self.preset_modes is not None and restored.preset_mode in self.preset_modes:
                self._attr_preset_mode = restored.preset_mode
            if restored.pre_custom_temperature is not None:
                self._pre_custom_temperature = float(restored.pre_custom_temperature)

        # Unavailable or unknown placeholder states carry no attributes worth restoring
        if old_state is not None and old_state.state not in self.hvac_modes:
            old_state = None

        if old_state is not None:
            if self.native_target_temperature is None:
                temperature = float_value(old_state.attributes.get(ATTR_TEMPERATURE))
                self._attr_native_target_temperature = (
                    temperature if temperature is not None else self._presets[PRESET_HOME]
                )
            if self.hvac_mode is None:
                self._attr_hvac_mode = HVACMode(old_state.state)
            if old_state.attributes.get(ATTR_SETPOINT):
                self._setpoint = old_state.attributes.get(ATTR_SETPOINT)
            if extra_data is None and old_state.attributes.get(ATTR_PRESET_MODE):
                self._attr_preset_mode = old_state.attributes.get(ATTR_PRESET_MODE)
            if old_state.attributes.get(ATTR_PRE_ACTIVITY_TEMPERATURE):
                self._pre_activity_temperature = old_state.attributes.get(
                    ATTR_PRE_ACTIVITY_TEMPERATURE
                )
            if old_state.attributes.get(ATTR_PRE_CUSTOM_TEMPERATURE):
                self._pre_custom_temperature = old_state.attributes.get(ATTR_PRE_CUSTOM_TEMPERATURE)
            self._restore_extras(old_state)
        else:
            if self.native_target_temperature is None:
                self._attr_native_target_temperature = self._presets[PRESET_HOME]
                _LOGGER.info(
                    "Nothing to restore, starting at the home temperature %s",
                    self.native_target_temperature,
                )
            if self.hvac_mode is None:
                self._attr_hvac_mode = self._default_hvac_mode

        if self._attr_preset_mode != PRESET_NONE and self._pre_custom_temperature is None:
            self._pre_custom_temperature = self.native_target_temperature

        self.async_write_ha_state()

    def _restore_extras(self, old_state: State) -> None:
        """Pick up the warm weather average, an absence and a window pause after a restart."""
        attributes = old_state.attributes
        self.plan_accuracy.restore(attributes.get("plan_accuracy"))
        self.gas_meter.restore(attributes.get("gas_meter"))
        self.gas_readings.restore(attributes.get("gas_meter_manual"))
        outside = float_value(attributes.get("outside_temperature"))
        if outside is not None and attributes.get("outside_temperature_source") == "sensor":
            self._last_outside = (outside, old_state.last_updated)
        mean = float_value(attributes.get("outside_temperature_mean"))
        if (
            self.warm_weather is not None
            and mean is not None
            and dt_util.utcnow() - old_state.last_updated <= WARM_WEATHER_RESTORE_AGE
        ):
            self.warm_weather.restore(mean, active=bool(attributes.get("warm_weather_shutdown")))
            self._warm_weather_was_active = self.warm_weather.active

        # Without these the preset the controller set itself would stay after the restart
        previous = attributes.get("presence_previous_preset")
        if (
            self.presence is not None
            and self.preset_mode == PRESET_AWAY
            and isinstance(previous, str)
            and (previous == PRESET_NONE or previous in (self.preset_modes or []))
        ):
            self._presence_previous_preset = previous
            self.presence.resume_away(monotonic())

        # The valve sets that cut ignitions out are known again at once
        self.flow_guard.restore(
            attributes.get("flow_guard_sets"), attributes.get("flow_guard_ignition_rise")
        )

        # A boost that already ran this week is not repeated after a restart
        if self.hot_water_schedule is not None:
            self.hot_water_schedule.restore_last_boost(attributes.get("hot_water_last_boost_week"))

        if (
            self.window_detector is not None
            and self.preset_mode == PRESET_ACTIVITY
            and attributes.get("window_open_detected") is True
        ):
            self._window_detected = True
            self.window_detector.resume(monotonic())

    async def async_save_learning(self) -> None:
        """Write what was learned and counted, so a stop or a reload loses none of it."""
        await self._async_run_guarded("totals save", self.boiler_stats.async_save)
        await self._async_run_guarded(
            "mould save", lambda: self.mould.async_save(dt_util.utcnow().timestamp())
        )
        if self.boiler_diagnostics is not None:
            await self._async_run_guarded("diagnostics save", self.boiler_diagnostics.async_save)
        await self._async_run_guarded("heat budget save", self.heat_budget.async_save)

    async def async_export_learning(self) -> None:
        """Write what was learned to a file in the configuration folder."""
        await self.async_save_learning()
        await self._async_run_guarded("flame save", self._coordinator.async_save_flame)
        path = await async_export_learning(self.hass, self._config_entry)
        _LOGGER.info("Exported what was learned to %s", path)
        persistent_notification.async_create(
            self.hass,
            f"Saved to `{path.name}` in the configuration folder.",
            title=f"{self._config_entry.title}: learning exported",
            notification_id=f"{DOMAIN}_{self._config_entry.entry_id}_export",
        )

    async def async_stop_control(self) -> None:
        """Wait for a running control loop and stop sending boiler commands."""
        async with self._control_lock:
            self.control_paused = True

    @contextlib.asynccontextmanager
    async def async_calibrating(self) -> AsyncGenerator[None]:
        """Pause control while the current task calibrates, so off, unload and stop cancel it."""
        self.calibration = asyncio.current_task()
        try:
            await self.async_stop_control()
            self.async_write_ha_state()
            yield
        finally:
            self.calibration = None
            self.control_paused = False
            self._last_control_at = dt_util.utcnow()
            self.async_write_ha_state()

    async def async_cancel_calibration(self) -> None:
        if (calibration := self.calibration) is not None:
            calibration.cancel()
            await asyncio.wait([calibration])

    @override
    @property
    def extra_restore_state_data(self) -> ClimateExtraStoredData:
        return ClimateExtraStoredData(
            self.hvac_mode,
            self.native_target_temperature,
            self._attr_preset_mode,
            self._pre_custom_temperature,
        )

    # ----------------------------------------------------------------- attributes

    def compute_extra_state_attributes(self) -> dict[str, Any]:
        coordinator = self._coordinator
        derivative = coordinator.boiler_temperature_derivative
        return {
            "error": self.error,
            "learn_only": self.learn_only,
            "setpoint": self._setpoint,
            "minimum_setpoint": self.minimum_setpoint_value,
            "outside_temperature": self.current_outside_temperature,
            "outside_temperature_source": self._outside_source,
            "current_humidity": self.current_humidity,
            "valves_open": self.valves_open,
            "block": self._block_status.value,
            "modulating": self._budget_overloaded,
            "relative_modulation_value": self.relative_modulation_value,
            "heating_kept_on": self._heating_is_kept_on,
            "boiler_flame_timing": coordinator.flame.average_on_time_seconds,
            "boiler_temperature_cold": coordinator.boiler_temperature_cold,
            "boiler_temperature_tracking": coordinator.boiler_temperature_tracking,
            "boiler_temperature_derivative": round(derivative, 3)
            if derivative is not None
            else None,
            "flame_losses_24h": coordinator.flame_losses_last_day,
            "pre_custom_temperature": self._pre_custom_temperature,
            "pre_activity_temperature": self._pre_activity_temperature,
            **self.heat_budget.attributes,
            **(self.boiler_diagnostics.attributes if self.boiler_diagnostics is not None else {}),
            **({"mould_risk": mould} if (mould := self.mould.attributes) else {}),
            **({"airing": self.airing} if self.airing is not None else {}),
            **self.flow_guard.attributes,
            "plan_accuracy": self.plan_accuracy.to_dict(),
            **(
                {"gas_meter": self.gas_meter.to_dict(), **self.gas_meter.attributes}
                if self._gas_meter_entity_id is not None
                else {
                    "gas_meter_manual": self.gas_readings.to_list(),
                    **self.gas_readings.attributes,
                }
                if self.gas_readings.readings
                else {}
            ),
            "block_setpoint_auto": self._block_setpoint_auto and not self.learn_only,
            **self.block_setpoint.attributes,
            **self._extras_attributes(),
        }

    def _extras_attributes(self) -> dict[str, Any]:
        attributes: dict[str, Any] = {"frost_protection_active": self._frost_active}
        if self.warm_weather is not None:
            attributes.update(self.warm_weather.attributes)
        if self.hot_water_schedule is not None:
            attributes["hot_water_setpoint_sent"] = self._hot_water_setpoint_sent
            attributes.update(self.hot_water_schedule.attributes)
        if self.presence is not None:
            attributes["occupancy"] = self.presence.state.value
            attributes["presence_previous_preset"] = self._presence_previous_preset
        if self.window_detector is not None:
            attributes["window_open_detected"] = self._window_detected
        if self.loop_measurement is not None and self.loop_measurement.running:
            attributes["loop_measurement_step"] = self.loop_measurement.step
        if self._loop_measurement_result is not None:
            attributes["loop_measurement"] = self._loop_measurement_result
        return attributes

    @property
    def control_problems(self) -> list[str]:
        """Return why the controller is not controlling the boiler while it should be."""
        if (
            self.hvac_mode != HVACMode.HEAT
            or self.control_paused
            or self.hass.state is not CoreState.running
        ):
            return []

        problems = []
        if not self._coordinator.online:
            problems.append("gateway_offline")
        if (
            self.native_current_temperature is None
            or self.native_target_temperature is None
            or self.current_outside_temperature is None
        ):
            problems.append("inputs_missing")
        if (
            self._coordinator.boiler_temperature is None
            and not self._coordinator.awaiting_boiler_data
        ):
            problems.append("boiler_data_missing")
        if not problems and dt_util.utcnow() - self._last_control_at > CONTROL_LOOP_STALL_TIME:
            problems.append("control_loop_stalled")
        return problems

    # -------------------------------------------------------------------- readings

    @callback
    def _async_update_sensor_values(self) -> None:
        """Read the inside temperature and humidity from their sensors.

        Sensors go stale by age without firing a state change, so readers refresh first.
        """
        self._attr_current_humidity = (
            None
            if self.humidity_sensor_entity_id is None
            else self._entity_state_float(self.humidity_sensor_entity_id)
        )
        self._attr_native_current_temperature = self._entity_state_float(
            self.inside_sensor_entity_id
        )

    @property
    def error(self) -> float:
        """How far the room is below its target."""
        if self.native_target_temperature is None or self.native_current_temperature is None:
            return 0.0
        return round(self.native_target_temperature - self.native_current_temperature, 2)

    @property
    def current_outside_temperature(self) -> float | None:
        """The outside temperature, held for a few hours through a sensor or internet outage.

        Without a reading the last one is kept, moved by what the hourly forecast expected since
        then, for up to six hours; only then do the inputs count as missing.
        """
        now = dt_util.utcnow()
        if (measured := self._measured_outside_temperature()) is not None:
            self._last_outside = (measured, now)
            self._outside_source = "sensor"
            return measured
        if self._last_outside is None or now - self._last_outside[1] > OUTSIDE_HOLD:
            self._outside_source = None
            return None
        value, seen = self._last_outside
        shift = self._forecast_shift(seen, now)
        self._outside_source = "held" if shift is None else "forecast"
        return round(value + (shift or 0.0), 1)

    def _forecast_shift(self, since: datetime, now: datetime) -> float | None:
        """Return how much the forecast expected the outside to change between two moments."""

        def at(moment: datetime) -> float | None:
            near = [
                (abs((when - moment).total_seconds()), temperature)
                for when, temperature, _ in self._weather_forecast
                if temperature is not None
                and abs((when - moment).total_seconds()) <= FORECAST_MATCH_SECONDS
            ]
            return min(near)[1] if near else None

        start, end = at(since), at(now)
        return None if start is None or end is None else end - start

    def _measured_outside_temperature(self) -> float | None:
        """Return the first outside sensor that reports, weather entities last."""
        for entity_id in sorted(self.outside_sensor_entities, key=lambda x: "sensor" not in x):
            state = self.hass.states.get(entity_id)
            if (
                state is None
                or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE)
                or is_state_stale(state, self._sensor_max_value_age)
            ):
                continue
            if sensor.DOMAIN in entity_id and (value := float_value(state.state)) is not None:
                return value
            if (
                weather.DOMAIN in entity_id
                and (value := float_value(state.attributes.get("temperature"))) is not None
            ):
                return value
        return None

    @property
    def setpoint(self) -> float | None:
        return self._setpoint

    @property
    def minimum_setpoint_value(self) -> float:
        """The setpoint of a block: calibrated, then followed from the block burns."""
        return self.block_setpoint.value

    def _entity_state_float(self, entity_id: str) -> float | None:
        if (entity := self.hass.states.get(entity_id)) is None:
            return None
        if is_state_stale(entity, self._sensor_max_value_age):
            return None
        if entity.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None
        return float_value(entity.state)

    def _water_meter_litres(self) -> float | None:
        return readings.water_meter_litres(self.hass, self._water_meter_entity_id)

    def _weather_air(self) -> tuple[float | None, float | None]:
        """Return the temperature (°C) and relative humidity outside.

        An outdoor humidity sensor goes with the outside temperature the controller uses;
        without one the weather entity gives both.
        """
        if self._outside_humidity_entity_id is not None:
            state = self.hass.states.get(self._outside_humidity_entity_id)
            humidity = float_value(state.state) if state is not None else None
            return self.current_outside_temperature, humidity
        return readings.weather_air(self.hass, self._weather_forecast_entity_id)

    def _wind_speed(self) -> float | None:
        return readings.wind_speed(self.hass, self._weather_forecast_entity_id)

    def _house_electricity(self) -> float | None:
        return readings.house_electricity(
            self.hass,
            self._electric_power_entity_id,
            self._outside_power_entity_ids,
            self._outside_power_threshold,
            self._sensor_max_value_age,
        )

    def _rooms_mean_temperature(self) -> float | None:
        return readings.rooms_mean_temperature(
            self.hass, self.native_current_temperature, self._rooms
        )

    async def _async_refresh_weather_forecast(self, _time: datetime | None = None) -> None:
        entity_id = self._weather_forecast_entity_id
        if entity_id is None:
            return
        try:
            response = await self.hass.services.async_call(
                weather.DOMAIN,
                "get_forecasts",
                {"entity_id": entity_id, "type": "hourly"},
                blocking=True,
                return_response=True,
            )
        except (HomeAssistantError, ValueError) as error:
            _LOGGER.debug("No hourly forecast from %s: %s", entity_id, error)
            return
        result = (response or {}).get(entity_id)
        entries = result.get("forecast") if isinstance(result, dict) else None
        self._weather_forecast = readings.hourly_forecast(entries)

    # ------------------------------------------------------------------------ rooms

    def _wants_heat(self, state: State | None) -> bool:
        return wants_heat(state, self._climate_valve_offset)

    @property
    def valves_open(self) -> bool:
        """Return True if a room loop is open; without room thermostats the loops always are."""
        if not self._rooms:
            return True
        return any(self._wants_heat(self.hass.states.get(room)) for room in self._rooms)

    def _open_room_loops(self) -> frozenset[str]:
        """Return the room thermostats whose valves have been open long enough."""
        return self._loops.open_loops(monotonic())

    def _valve_opening_remaining(self) -> float:
        """Return how long the boiler still waits for a valve that just started opening."""
        if self._valve_opening_time <= 0 or not self._valves_opening_since:
            return 0.0
        # One valve open long enough already gives the water somewhere to go
        opened_for = monotonic() - min(self._valves_opening_since.values())
        return max(0.0, self._valve_opening_time - opened_for)

    def async_track_sensor_temperature(self, entity_id: str) -> None:
        """Follow the sensor a room thermostat controls with."""
        if entity_id in self._sensors:
            return
        self._sensors.append(entity_id)
        self.async_on_remove(
            async_track_state_change_event(self.hass, [entity_id], self._async_room_sensor_changed)
        )

    # ----------------------------------------------------------------------- events

    async def _async_thermostat_changed(self, event: Event[EventStateChangedData]) -> None:
        """Follow the target of the connected thermostat."""
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        if old_state is None or old_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        if new_state is None or new_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        # A thermostat in off or auto reports no target
        if (temperature := new_state.attributes.get("temperature")) is None:
            return
        if (
            old_state.state != new_state.state
            or old_state.attributes.get("temperature") != temperature
        ):
            await self.async_set_target_temperature(float(temperature), cascade=False)

    async def _async_inside_sensor_changed(self, event: Event[EventStateChangedData]) -> None:
        self._async_update_sensor_values()
        new_state = event.data.get("new_state")
        if new_state is None or new_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        self.async_write_ha_state()
        self.schedule_control_heating_loop()

    async def _async_outside_entity_changed(self, event: Event[EventStateChangedData]) -> None:
        if event.data.get("new_state") is None:
            return
        self.async_write_ha_state()
        self.schedule_control_heating_loop()

    async def _async_room_changed(self, event: Event[EventStateChangedData]) -> None:
        """Follow a room thermostat: its valve, its sensor and its target."""
        entity_id = event.data["entity_id"]
        new_state = event.data.get("new_state")
        open_ = self._wants_heat(new_state)
        self._loops.seen(entity_id, open_=open_, now=monotonic())
        if open_:
            self._valves_opening_since.setdefault(entity_id, monotonic())
        else:
            self._valves_opening_since.pop(entity_id, None)

        if new_state is None:
            return
        if event.data.get("old_state") is None and (
            sensor_id := new_state.attributes.get(SENSOR_TEMPERATURE_ID)
        ):
            self.async_track_sensor_temperature(sensor_id)
        self.schedule_control_heating_loop()

    async def _async_room_sensor_changed(self, event: Event[EventStateChangedData]) -> None:
        new_state = event.data.get("new_state")
        if new_state is None or new_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        self.schedule_control_heating_loop()

    async def async_window_sensor_changed(self, event: Event[EventStateChangedData]) -> None:
        """Pause the heating while a window stays open, and restore the target once it closes."""
        new_state = event.data.get("new_state")
        if new_state is None or new_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return

        if new_state.state == STATE_ON:
            if self.preset_mode == PRESET_ACTIVITY or (
                self._window_sensor_handle is not None and not self._window_sensor_handle.done()
            ):
                return
            try:
                self._window_sensor_handle = asyncio.create_task(
                    asyncio.sleep(self._window_minimum_open_time)
                )
                self._pre_activity_temperature = self.native_target_temperature or self.min_temp
                await self._window_sensor_handle
                await self.async_set_preset_mode(PRESET_ACTIVITY)
            except asyncio.CancelledError:
                _LOGGER.debug("Window closed before minimum open time.")
            return

        if new_state.state == STATE_OFF:
            if self._window_sensor_handle is not None:
                self._window_sensor_handle.cancel()
                self._window_sensor_handle = None
            if self.preset_mode == PRESET_ACTIVITY:
                await self.async_set_temperature(temperature=self._pre_activity_temperature)

    # ----------------------------------------------------------------- control loop

    @callback
    def schedule_control_heating_loop(
        self, _time: datetime | None = None, *, force: bool = False
    ) -> None:
        """Run the control loop soon; changes within ten seconds run it once."""
        if force:
            if self._control_heating_loop_unsub is not None:
                self._control_heating_loop_unsub()
                self._control_heating_loop_unsub = None
            self.hass.async_create_task(self.async_control_heating_loop())
            return
        if self._control_heating_loop_unsub is not None:
            return
        self._control_heating_loop_unsub = async_call_later(
            self.hass, 10, HassJob(self.async_control_heating_loop)
        )

    async def async_control_heating_loop(self, _time: datetime | None = None) -> None:
        """Learn, decide the block and drive the boiler."""
        if self._control_heating_loop_unsub is not None:
            self._control_heating_loop_unsub()
            self._control_heating_loop_unsub = None

        async with self._control_lock:
            self._async_update_sensor_values()

            # Totals and diagnostics also run while switched off, so summer hot water counts too
            self._run_guarded("monitors", self._update_monitors)
            self._run_guarded("mould risk", self._update_mould)
            self._run_guarded("warm weather", self._update_warm_weather)
            await self._async_run_guarded("hot water", self._async_control_hot_water)
            await self._async_run_guarded(
                "loop measurement restore", self._async_retry_interrupted_measurement
            )

            if (
                self.hvac_mode != HVACMode.HEAT
                or self.control_paused
                or not self._coordinator.online
            ):
                # Learning only, the boiler's own thermostat keeps it from freezing
                if (
                    self.hvac_mode == HVACMode.OFF
                    and self._coordinator.online
                    and not self.learn_only
                ):
                    await self._async_run_guarded("frost protection", self._async_frost_protection)
                return

            await self._async_run_guarded("presence", self._async_update_presence)
            await self._async_run_guarded("window detection", self._async_detect_window)

            if not await self._async_inputs_present():
                return

            await self._coordinator.async_control_heating_loop(block_state=self._block_state())

            # Warm weather: central heating stays off, hot water keeps working
            if self._warm_weather_shutdown():
                self._block_status = BlockStatus.OFF
                self._setpoint = MINIMUM_SETPOINT
                await self._coordinator.async_set_control_setpoint(MINIMUM_SETPOINT)
                await self.async_set_heater_state(DeviceState.OFF)
                self._last_control_at = dt_util.utcnow()
                self.async_write_ha_state()
                return

            # Without open valves there is no demand, and the budget holds its blocks back
            if (valves_open := self.valves_open) != self._valves_open:
                _LOGGER.info(
                    "Room valves %s.", "open, heating resumes" if valves_open else "all closed"
                )
                self._valves_open = valves_open

            self._run_guarded("heat budget", self._update_heat_budget)
            self._run_guarded("plan accuracy", self._update_plan_accuracy)
            self._block_status = (
                self.heat_budget.status
                if valves_open and not self._budget_overloaded
                else BlockStatus.OFF
            )

            # The next flame-off must be judged against the block after this step
            self._coordinator.update_flame(block_state=self._block_state())

            await self._async_control_setpoint()
            self._last_control_at = dt_util.utcnow()
            self._run_guarded("block setpoint", self._follow_block_setpoint)
            await self._async_control_relative_modulation()

            if (
                self._push_setpoint_to_thermostat
                and self._coordinator.control_thermostat_setpoint != self.native_target_temperature
                and self.native_target_temperature is not None
            ):
                await self._coordinator.async_set_control_thermostat_setpoint(
                    self.native_target_temperature
                )

            # The off check runs every time, so it sees each pause start
            kept_on = self._heating_kept_on_between_blocks()
            await self.async_set_heater_state(
                DeviceState.ON
                if (self._setpoint is not None and self._setpoint > MINIMUM_SETPOINT)
                or kept_on
                # The pump keeps running while the ignition waits, which cools the boiler
                or self._relight_hold_since is not None
                or self._relight_hot_water_seen
                or self._flow_waiting
                else DeviceState.OFF
            )

            self.async_write_ha_state()

    async def _async_inputs_present(self) -> bool:
        """Return True with every input known; hold, then release the boiler while not."""
        if (
            self.native_current_temperature is not None
            and self.native_target_temperature is not None
            and self.current_outside_temperature is not None
        ):
            self._inputs_missing_since = None
            self._inputs_missing_released = False
            return True

        now = dt_util.utcnow()
        if self._inputs_missing_since is None:
            self._inputs_missing_since = now

        # The gateway hands the boiler back to the room thermostat when the override is not
        # refreshed
        if self._setpoint is not None and now - self._inputs_missing_since < (
            INPUTS_MISSING_GRACE_PERIOD
        ):
            await self._coordinator.async_set_control_setpoint(
                min(self._setpoint, self._coordinator.maximum_setpoint)
            )
        elif (
            now - self._inputs_missing_since >= INPUTS_MISSING_GRACE_PERIOD
            and not self._inputs_missing_released
        ):
            _LOGGER.warning(
                "Inputs missing for %s, handing the boiler back to the room thermostat.",
                INPUTS_MISSING_GRACE_PERIOD,
            )
            self._setpoint = None
            self._inputs_missing_released = True
            await self._coordinator.async_release_control()
            self.async_write_ha_state()
        return False

    @property
    def learn_only(self) -> bool:
        """Return True while the boiler is only read and learned from."""
        return self._coordinator.learn_only

    def _update_plan_accuracy(self) -> None:
        coordinator = self._coordinator
        burning = coordinator.flame_active and not coordinator.heating_hot_water
        self.plan_accuracy.update(
            monotonic(),
            dt_util.now().date().isoformat(),
            counting=True,
            need_kw=self.heat_budget.need,
            heat_kw=self._heating_power() * self._power_factor() if burning else 0.0,
            error_k=self.error
            if self.native_current_temperature is not None
            and self.native_target_temperature is not None
            else None,
        )

    def _power_factor(self) -> float:
        """Return the gas meter's correction of the burner power, 1 without one."""
        if self._gas_meter_entity_id is not None:
            return self.gas_meter.factor or 1.0
        return self.gas_readings.factor or 1.0

    def record_gas_meter_reading(self, meter_m3: float) -> None:
        """Take a gas meter reading typed in by hand."""
        self.gas_readings.add(
            dt_util.utcnow().timestamp(),
            meter_m3=meter_m3,
            estimate_m3=float(self.boiler_stats.totals["gas_m3"]),
        )
        _LOGGER.info(
            "Gas meter read at %.3f m³; correction %s.", meter_m3, self.gas_readings.factor
        )
        self.async_write_ha_state()

    def _block_state(self) -> BlockState | None:
        # Learning only, the burns follow the boiler's own thermostat, not the plan
        if self.learn_only:
            return None
        on_seconds = self.heat_budget.duty_cycle[0] if self._block_status == BlockStatus.ON else 0
        return BlockState(status=self._block_status, on_seconds=on_seconds or None)

    def _update_heat_budget(self) -> None:
        if (
            not self._anti_cycling_configured
            and (learned := self._coordinator.learned_relight_wait_seconds) is not None
        ):
            self.heat_budget.set_minimum_off(learned)
        self.heat_budget.update(self._heat_budget_inputs())
        overloaded = self.heat_budget.overloaded and self._coordinator.supports_setpoint_management
        if overloaded != self._budget_overloaded:
            if overloaded:
                _LOGGER.info(
                    "The house needs more than the minimum power, the boiler modulates now."
                )
            else:
                _LOGGER.info("The house needs less than the minimum power, blocks resume.")
            self._budget_overloaded = overloaded

    def _follow_block_setpoint(self) -> None:
        """Move the block setpoint after cut-short blocks, or towards a plateau well below it."""
        coordinator = self._coordinator
        if (
            not self._block_setpoint_auto
            or self.learn_only
            or not coordinator.supports_setpoint_management
        ):
            return
        block = min(self.minimum_setpoint_value, coordinator.maximum_setpoint)
        burning = (
            coordinator.flame_active
            and not coordinator.heating_hot_water
            and self._block_status == BlockStatus.ON
            and not self._budget_overloaded
            and not self._measuring_loops
            and self._setpoint == block
        )
        previous = self.block_setpoint.value
        changed = self.block_setpoint.update(
            monotonic(),
            burning=burning,
            flow=coordinator.boiler_temperature,
            cut_short_ends=coordinator.flame.cut_short_burn_ends,
            water_limited=bool(self._rooms)
            and self.flow_guard.too_little_flow(self._open_room_loops()),
            maximum=coordinator.maximum_setpoint,
        )
        if changed is None:
            return
        if changed > previous:
            _LOGGER.warning(
                "The boiler cut block burns short at %.1f°C; the block setpoint goes up to %.1f°C.",
                previous,
                changed,
            )
        else:
            _LOGGER.info(
                "Block burns settled at %.1f°C at most; the block setpoint comes down to %.1f°C.",
                self.block_setpoint.plateau or 0.0,
                changed,
            )
        # Kept for the next start; no reload, the tuner already uses it
        entry = self._config_entry
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_MINIMUM_SETPOINT: changed}
        )

    async def _async_control_setpoint(self) -> None:
        """Send the setpoint of this step: a block, a pause or modulation."""
        coordinator = self._coordinator
        on = self._block_status == BlockStatus.ON
        # Followed in every phase, so a block that starts right after a reheat is held too;
        # learning only, nothing is lit or held, so they are left alone
        holding = not self.learn_only and self._hold_relight_after_hot_water(on_block=on)
        waiting = not self.learn_only and self._wait_for_flow(on_block=on)

        if self._measuring_loops:
            # Keep the burner on at minimum power while the loops are measured
            setpoint = coordinator.maximum_setpoint
        elif self._budget_overloaded and self._valves_open:
            # The boiler modulates up to the floor's limit; its modulation is capped to the need
            setpoint = coordinator.maximum_setpoint
        elif on and not (holding or waiting):
            setpoint = self.minimum_setpoint_value
        else:
            setpoint = MINIMUM_SETPOINT

        self._setpoint = min(setpoint, coordinator.maximum_setpoint)
        await coordinator.async_set_control_setpoint(self._setpoint)

    # ------------------------------------------------------------ the protections

    def _wait_for_flow(self, *, on_block: bool) -> bool:
        """Return True while a block waits for a room valve or for its water to cool."""
        if not on_block or not self._rooms:
            self._flow_waiting = False
            return False
        coordinator = self._coordinator
        if self._flow_waiting and coordinator.hot_water_active:
            # The boiler heats its cylinder meanwhile; the heating ignition still waits after it
            return True
        loops = self._open_room_loops()
        temperatures = [
            t
            for t in (coordinator.boiler_temperature, coordinator.return_temperature)
            if t is not None
        ]
        water = min(temperatures) if temperatures else None
        setpoint = min(self.minimum_setpoint_value, coordinator.maximum_setpoint)
        waiting = self.flow_guard.wait(
            monotonic(), flame=coordinator.flame_active, loops=loops, water=water, setpoint=setpoint
        )
        if waiting != self._flow_waiting:
            self._log_flow_wait(waiting=waiting, loops=loops, water=water)
            self._flow_waiting = waiting
        if waiting and self.flow_guard.holding_on and not self._flow_holding_on:
            rise = self.flow_guard.ignition_rise(loops)
            _LOGGER.info(
                "The heating ignition waited its longest, but the water stays at %s°C: with a "
                "rise of %s K it would cut out again. It keeps waiting for another loop or "
                "cooler water; the heat carries over.",
                "?" if water is None else f"{water:.1f}",
                "?" if rise is None else f"{rise:.0f}",
            )
        self._flow_holding_on = waiting and self.flow_guard.holding_on
        return waiting

    def _log_flow_wait(self, *, waiting: bool, loops: frozenset[str], water: float | None) -> None:
        names = ", ".join(sorted(loops)) or "the always open loops"
        minutes = self.flow_guard.maximum_wait_seconds // 60
        rise = self.flow_guard.ignition_rise(loops)
        if waiting and rise is not None and water is not None:
            _LOGGER.info(
                "With only %s open the water rises %.0f K at an ignition; the heating ignition "
                "waits for the water to cool from %.1f°C or another loop to open (at most %d "
                "minutes).",
                names,
                rise,
                water,
                minutes,
            )
        elif waiting:
            _LOGGER.info(
                "Too little water flows with only %s open; the heating ignition waits for "
                "another loop to open (at most %d minutes).",
                names,
                minutes,
            )
        elif self.flow_guard.release_reason == "cooled" and water is not None:
            _LOGGER.info(
                "The water cooled to %.1f°C; the heating ignition goes ahead with %s open.",
                water,
                names,
            )
        elif self.flow_guard.release_reason == "limit":
            _LOGGER.info(
                "The heating ignition waited its longest; it goes ahead with %s open.", names
            )
        else:
            _LOGGER.info("The heating ignition goes ahead with %s open.", names)

    def _hold_relight_after_hot_water(self, *, on_block: bool) -> bool:
        """Return True while a heating ignition right after a cylinder reheat is held back."""
        if self._relight_margin <= 0:
            self._relight_hot_water_seen = False
            self._relight_hold_since = None
            return False
        coordinator = self._coordinator
        now = monotonic()
        if coordinator.heating_hot_water:
            self._relight_hot_water_seen = True
            self._relight_hold_since = None
            # Held down already while the boiler flags the reheat, which runs on its own
            # setpoint: a control step comes only every so often, and the boiler lights for
            # heating within half a minute of the reheat ending. An unflagged reheat is only
            # told by the burn itself, so it is not held during
            return coordinator.hot_water_active
        if self._relight_hot_water_seen:
            self._relight_hot_water_seen = False
            self._relight_hold_since = now
        started = self._relight_hold_since
        if started is None:
            return False

        held = now - started
        flow = coordinator.boiler_temperature
        cooled = flow is not None and flow <= self.minimum_setpoint_value - self._relight_margin
        burning = coordinator.flame_active and held >= HOT_WATER_TAIL_SECONDS
        if (
            burning
            or held >= HOT_WATER_RELIGHT_MAXIMUM_SECONDS
            or (held >= HOT_WATER_RELIGHT_MINIMUM_SECONDS and cooled)
        ):
            self._relight_hold_since = None
            if on_block and not burning:
                _LOGGER.info(
                    "Heating relights %.0fs after hot water, with the flow at %s°C.",
                    held,
                    "?" if flow is None else f"{flow:.1f}",
                )
            return False
        return True

    @property
    def heating_kept_on(self) -> bool:
        """Return True while heating stays enabled through a pause without burning."""
        return self._heating_is_kept_on

    @property
    def _heating_is_kept_on(self) -> bool:
        return (
            self.hvac_mode == HVACMode.HEAT
            and self._pause_since is not None
            and self._keep_heating_suspended_until is None
            and not self._kept_on_released
        )

    def _heating_kept_on_between_blocks(self) -> bool:
        """Return True if central heating stays enabled through this pause."""
        coordinator = self._coordinator
        if (
            not self._keep_heating_between_blocks
            or self.learn_only
            or not coordinator.supports_setpoint_management
            or self._budget_overloaded
            or self._block_status != BlockStatus.OFF
        ):
            self._pause_since = None
            self._kept_on_carried_burn = False
            # Only a block warms the water again
            if self._block_status == BlockStatus.ON or self._budget_overloaded:
                self._kept_on_released = False
            return False

        now = monotonic()
        if self._pause_since is None:
            self._pause_since = now
            self._kept_on_carried_burn = (
                coordinator.flame_active and not coordinator.heating_hot_water
            )

        if self._keep_heating_suspended_until is not None:
            if now < self._keep_heating_suspended_until:
                return False
            self._keep_heating_suspended_until = None

        # A boiler lowers its setpoint gradually and stops only once the water is a few kelvin
        # above it, so the block's burn runs on into the pause for a minute or three. It is
        # left to go out by itself (the heat budget counts its heat): switching heating off to
        # end it swings a combi boiler's diverter valve to the cylinder, which cools it. Only a
        # burn that does not end is stopped that way
        if self._kept_on_carried_burn:
            if coordinator.flame_active and not coordinator.heating_hot_water:
                return now - self._pause_since < KEEP_HEATING_CARRIED_BURN_SECONDS
            self._kept_on_carried_burn = False

        # The setpoint the boiler reports lags the off setpoint for a few seconds
        if self._kept_on_released or (
            now - self._pause_since > KEEP_HEATING_FLAME_GRACE_SECONDS
            and self._kept_on_water_near_boiler_minimum()
        ):
            if not self._kept_on_released:
                self._kept_on_released = True
                _LOGGER.info(
                    "The water cooled to %.1f °C, close to the lowest setpoint the boiler accepts; "
                    "heating stays disabled until the next block.",
                    coordinator.boiler_temperature,
                )
            return False

        # A boiler that raises the off setpoint to its own minimum lights against it; the
        # block's flame is given time to go out first
        if (
            not coordinator.flame_active
            or coordinator.heating_hot_water
            or now - self._pause_since <= KEEP_HEATING_FLAME_GRACE_SECONDS
        ):
            # A short heating burn ended before it could be judged: the boiler lit against its
            # own minimum when its anti-cycling ran out, and would do so again
            lit = self._kept_on_flame_since is not None
            self._kept_on_flame_since = None
            if lit and not coordinator.flame_active and not coordinator.heating_hot_water:
                self._kept_on_released = True
                _LOGGER.info(
                    "The boiler lit briefly in a pause; heating stays disabled until the next "
                    "block."
                )
                return False
            return True

        # A hot water burn the boiler does not flag is told by its water within a minute
        if self._kept_on_flame_since is None:
            self._kept_on_flame_since = now
        if now - self._kept_on_flame_since < KEEP_HEATING_FLAME_JUDGE_SECONDS:
            return True

        self._kept_on_flame_since = None
        self._keep_heating_suspended_until = now + KEEP_HEATING_SUSPEND_SECONDS
        _LOGGER.warning(
            "The boiler lit in a pause with heating left enabled; disabling heating between "
            "blocks for the next %d minutes.",
            KEEP_HEATING_SUSPEND_SECONDS // 60,
        )
        return False

    def _kept_on_water_near_boiler_minimum(self) -> bool:
        """Return True once the water in a pause nears the setpoint the boiler really uses.

        Boilers raise a setpoint below their minimum to that minimum (the Lumea and other Baxi
        boards to 25 °C), so with heating enabled they light as soon as the water cools to it.
        """
        coordinator = self._coordinator
        if coordinator.flame_active or (flow := coordinator.boiler_temperature) is None:
            return False
        # The reported setpoint counts once the boiler shows it raised the off setpoint
        reported = coordinator.setpoint
        if reported is not None and reported >= coordinator.minimum_setpoint:
            reported = None
        floors = [
            value for value in (coordinator.minimum_heating_setpoint, reported) if value is not None
        ]
        if not floors:
            return False
        return flow <= max(floors) + KEEP_HEATING_RELEASE_MARGIN

    # ------------------------------------------------------------------ modulation

    @property
    def relative_modulation_value(self) -> int:
        """The highest modulation the boiler may use in this step."""
        coordinator = self._coordinator
        if coordinator.heating_hot_water:
            return self._maximum_relative_modulation
        if self._budget_overloaded and not self._measuring_loops:
            return self._modulation_for_need()
        # Blocks, the loop measurement and heating kept on between blocks burn at the minimum
        return MINIMUM_RELATIVE_MODULATION

    def _modulation_for_need(self) -> int:
        """Cap the modulation to the share of the boiler's range the house needs, with a margin."""
        capacity = self._coordinator.boiler_capacity
        minimum = self._minimum_power()
        if capacity is None or capacity <= minimum:
            return self._maximum_relative_modulation
        share = (self.heat_budget.need - minimum) / (capacity - minimum)
        modulation = math.ceil(max(0.0, share) * 100) + MODULATION_MARGIN
        return max(MINIMUM_RELATIVE_MODULATION, min(modulation, self._maximum_relative_modulation))

    async def _async_control_relative_modulation(self) -> None:
        coordinator = self._coordinator
        if not coordinator.supports_relative_modulation_management:
            return
        value = self.relative_modulation_value
        # Geminox boilers take nothing below 10 %
        if isinstance(coordinator.manufacturer, Geminox):
            value = max(10, value)
        if (
            coordinator.control_max_relative_modulation
            == value
            == coordinator.maximum_relative_modulation_value
        ):
            return
        await coordinator.async_set_control_max_relative_modulation(value)

    def _modulation_capped(self) -> bool:
        """Return True while the burner is held at its minimum modulation."""
        # Geminox boilers are never sent less than 10 %, so they are not at their minimum then
        return (
            self._coordinator.supports_relative_modulation_management
            and self.relative_modulation_value == MINIMUM_RELATIVE_MODULATION
            and not isinstance(self._coordinator.manufacturer, Geminox)
        )

    # ------------------------------------------------------------------ the budget

    def _heat_budget_inputs(self) -> HeatBudgetInputs:
        """Collect what the heat budget needs for this control step."""
        coordinator = self._coordinator
        now_utc = dt_util.utcnow()

        # The heat released now reaches the rooms over the next hours
        horizon = now_utc + timedelta(hours=self._forecast_hours)
        upcoming = [
            entry
            for entry in self._weather_forecast
            if now_utc - timedelta(hours=1) < entry[0] <= horizon
        ]
        temperatures = [temperature for _, temperature, _ in upcoming if temperature is not None]
        latitude, longitude = self.hass.config.latitude, self.hass.config.longitude
        sunshine = [
            sun_factor(when, latitude, longitude, cloud)
            for when, _, cloud in upcoming
            if cloud is not None
        ]

        comfort: bool | None = None
        next_change: datetime | None = None
        if self._comfort_schedule_entity_id is not None and (
            schedule := self.hass.states.get(self._comfort_schedule_entity_id)
        ):
            if schedule.state in (STATE_ON, STATE_OFF):
                comfort = schedule.state == STATE_ON
            next_event = schedule.attributes.get("next_event")
            if isinstance(next_event, datetime):
                next_change = next_event
            elif next_event is not None:
                next_change = dt_util.parse_datetime(str(next_event))
            if next_change is not None:
                next_change = dt_util.as_utc(next_change)

        return HeatBudgetInputs(
            now=monotonic(),
            wall_time=now_utc,
            indoor=self.native_current_temperature,
            target=self.native_target_temperature,
            outdoor=self.current_outside_temperature,
            heating_power_kw=float(self._heating_power()) * self._power_factor(),
            minimum_power_kw=float(self._minimum_power()) * self._power_factor(),
            flame_active=coordinator.flame_active,
            hot_water_active=coordinator.heating_hot_water,
            outdoor_forecast=sum(temperatures) / len(temperatures) if temperatures else None,
            outdoor_forecast_now=temperatures[0] if temperatures else None,
            solar=sunshine[0] if sunshine else None,
            solar_forecast=sum(sunshine) / len(sunshine) if sunshine else None,
            wind=self._wind_speed(),
            cut_short_burn_ends=coordinator.flame.cut_short_burn_ends,
            flame_loss_ends=coordinator.flame.flame_loss_ends,
            comfort=comfort,
            next_comfort_change=next_change,
            setback=self._setback_temperature,
            heating_allowed=self._valves_open is not False,
            window_open=self._window_detected or self.preset_mode == PRESET_ACTIVITY,
            indoor_mean=self._rooms_mean_temperature(),
            electric_power_kw=self._house_electricity(),
        )

    def _burner_share(self) -> float | None:
        """Where the burner is between its minimum and maximum power (0..1), if it tells."""
        reading = float_value(self._coordinator.relative_modulation_value)
        if reading is None:
            return None
        return self._modulation_scale.share(reading)

    def _gas_use(self) -> float | None:
        """Gas the burner uses now in m³/h, from the consumption options and the modulation."""
        if self._minimum_consumption <= 0 or self._maximum_consumption <= 0:
            return None
        return self._minimum_consumption + (self._burner_share() or 0.0) * (
            self._maximum_consumption - self._minimum_consumption
        )

    def _minimum_power(self) -> float:
        """Return the burner's lowest heat output in kW."""
        capacity = self._coordinator.minimum_boiler_capacity
        if capacity is not None and capacity > 0:
            return float(capacity)
        if self._minimum_consumption > 0:
            return self._minimum_consumption * self._gas_energy_content
        return FALLBACK_MINIMUM_POWER

    def _known_heating_power(self) -> float | None:
        """Return the burner's heat output in kW while it burns, or None when nothing tells."""
        capacity = self._coordinator.boiler_capacity
        minimum = self._coordinator.minimum_boiler_capacity
        share = self._burner_share()
        if (
            capacity is not None
            and minimum is not None
            and share is not None
            and capacity > 0
            and minimum > 0
        ):
            return float(minimum + (capacity - minimum) * share)
        if (gas := self._gas_use()) is not None:
            return gas * self._gas_energy_content
        return None

    def _heating_power(self) -> float:
        """Return the burner's heat output in kW for the heat budget.

        Without a known power the budget counts in units of the minimum power, which still
        doses the right burn time because the heat loss is learned in the same units.
        """
        return self._known_heating_power() or self._minimum_power()

    # ------------------------------------------------------------------- guarding

    def _run_guarded(self, name: str, update: Callable[[], None]) -> None:
        """Keep a failure in the totals, diagnostics or heat budget from stopping the control."""
        try:
            update()
        except Exception:
            if name not in self._failed_monitors:
                _LOGGER.exception("The %s failed, the heating control continues without it", name)
                self._failed_monitors.add(name)
        else:
            self._failed_monitors.discard(name)

    async def _async_run_guarded(
        self, name: str, update: Callable[[], Coroutine[Any, Any, None]]
    ) -> None:
        """Like _run_guarded, for the extras that call services."""
        try:
            await update()
        except Exception:
            if name not in self._failed_monitors:
                _LOGGER.exception("The %s failed, the heating control continues without it", name)
                self._failed_monitors.add(name)
        else:
            self._failed_monitors.discard(name)

    # --------------------------------------------------------------------- extras

    async def _async_frost_protection(self) -> None:
        """Heat a room that gets this cold while switched off, then hand the boiler back."""
        indoor = self.native_current_temperature
        threshold = self._frost_temperature
        if self.control_paused or threshold <= 0 or indoor is None:
            active = False
        elif indoor <= threshold:
            active = True
        elif indoor >= threshold + FROST_PROTECTION_HYSTERESIS:
            active = False
        else:
            active = self._frost_active

        if active:
            if not self._frost_active:
                _LOGGER.warning(
                    "The room is at %.1f °C while switched off; heating for frost protection.",
                    indoor,
                )
            setpoint = min(FROST_PROTECTION_SETPOINT, self._coordinator.maximum_setpoint)
            self._setpoint = setpoint
            # Refreshed every loop, so the gateway keeps the override
            await self._coordinator.async_set_control_setpoint(setpoint)
            await self._coordinator.async_set_heater_state(DeviceState.ON)
        elif self._frost_active:
            _LOGGER.info("Frost protection ended at %.1f °C.", indoor or 0.0)
            self._setpoint = None
            await self._coordinator.async_set_heater_state(DeviceState.OFF)
            await self._coordinator.async_release_control()

        if active != self._frost_active:
            self._frost_active = active
            self.async_write_ha_state()

    @property
    def _measuring_loops(self) -> bool:
        return self.loop_measurement is not None and self.loop_measurement.running

    def _forecast_mean(self, hours: float) -> float | None:
        """Mean outside temperature of the next hours: the measured one plus the forecast trend."""
        now = dt_util.utcnow()
        values = [
            temperature
            for moment, temperature, _ in self._weather_forecast
            if temperature is not None
            and now - timedelta(hours=1) < moment <= now + timedelta(hours=hours)
        ]
        outdoor = self.current_outside_temperature
        if not values or outdoor is None:
            return None
        return outdoor + sum(values) / len(values) - values[0]

    def _update_warm_weather(self) -> None:
        """Follow the daily mean outside temperature, also while switched off."""
        if self.warm_weather is not None:
            self.warm_weather.update(
                monotonic(), self.current_outside_temperature, self._forecast_mean(12)
            )

    def _warm_weather_shutdown(self) -> bool:
        if self.warm_weather is None or self._measuring_loops:
            return False
        active = self.warm_weather.active
        if active != self._warm_weather_was_active:
            _LOGGER.info(
                "Warm weather: central heating %s (daily mean %s °C).",
                "off" if active else "back on",
                self.warm_weather.mean,
            )
            self._warm_weather_was_active = active
        return active

    async def _async_control_hot_water(self) -> None:
        schedule = self.hot_water_schedule
        # A setpoint sent into an outage would be lost and not sent again; learning only, none
        # is sent at all
        if schedule is None or not self._coordinator.online or self.learn_only:
            return
        comfort: bool | None = None
        if self._hot_water_schedule_entity_id is not None and (
            state := self.hass.states.get(self._hot_water_schedule_entity_id)
        ):
            comfort = {STATE_ON: True, STATE_OFF: False}.get(state.state)
        target = schedule.target(
            dt_util.now(),
            comfort=comfort,
            temperature=self._coordinator.hot_water_temperature,
            maximum=self._coordinator.maximum_hot_water_setpoint,
        )
        target = min(
            max(target, self._coordinator.minimum_hot_water_setpoint),
            self._coordinator.maximum_hot_water_setpoint,
        )
        if target != self._hot_water_setpoint_sent:
            _LOGGER.info("Hot water schedule sets the cylinder to %.0f °C.", target)
            await self._coordinator.async_set_control_hot_water_setpoint(target)
            self._hot_water_setpoint_sent = target

    def _someone_home(self) -> bool | None:
        known = [
            reading
            for entity_id in self._presence_entity_ids
            if (
                reading := is_home(
                    state.state if (state := self.hass.states.get(entity_id)) else None
                )
            )
            is not None
        ]
        return any(known) if known else None

    def _return_distance_km(self) -> float | None:
        if self._proximity_entity_id is None:
            return None
        state = self.hass.states.get(self._proximity_entity_id)
        if state is None or (value := float_value(state.state)) is None:
            return None
        unit = state.attributes.get("unit_of_measurement")
        return value * DISTANCE_TO_KM.get(str(unit), 1.0)

    async def _async_update_presence(self) -> None:
        if self.presence is None:
            return
        previous = self.presence.state
        occupancy = self.presence.update(
            monotonic(), home=self._someone_home(), distance_km=self._return_distance_km()
        )
        if occupancy == previous:
            return
        if occupancy == Occupancy.AWAY:
            if self.preset_mode in (PRESET_NONE, PRESET_HOME, PRESET_COMFORT):
                _LOGGER.info("Nobody is home, switching to the away preset.")
                self._presence_previous_preset = self.preset_mode
                await self.async_set_preset_mode(PRESET_AWAY)
        elif self._presence_previous_preset is not None:
            if self.preset_mode == PRESET_AWAY:
                _LOGGER.info("Someone is %s, restoring the preset.", occupancy.value)
                await self.async_set_preset_mode(self._presence_previous_preset)
            self._presence_previous_preset = None

    async def _async_detect_window(self) -> None:
        if self.window_detector is None:
            return
        detected = self.window_detector.update(monotonic(), self.native_current_temperature)
        if detected == self._window_detected:
            return
        if detected:
            # A contact sensor that already set the activity preset stays in charge
            if self.preset_mode == PRESET_ACTIVITY:
                return
            _LOGGER.info("The room temperature drops fast, pausing the heating for a window.")
            self._pre_activity_temperature = self.native_target_temperature or self.min_temp
            await self.async_set_preset_mode(PRESET_ACTIVITY)
        elif self.preset_mode == PRESET_ACTIVITY:
            _LOGGER.info("No more fast drop, restoring the target.")
            await self.async_set_temperature(temperature=self._pre_activity_temperature)
        self._window_detected = detected

    # ----------------------------------------------------------- loop measurement

    async def async_measure_loops(self) -> None:
        """Measure the water flow of each loop, one room at a time."""
        if self._measuring_loops or self._interrupted_rooms:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="loop_measurement_running"
            )
        rooms = self.loop_monitor.rooms if self.loop_monitor is not None else []
        # Learning only, the boiler would not burn for it while the rooms are switched around
        if (
            not rooms
            or self.learn_only
            or self.hvac_mode != HVACMode.HEAT
            or not self._coordinator.supports_setpoint_management
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="loop_measurement_unavailable"
            )
        self.loop_measurement = LoopMeasurement(
            self.hass,
            list(rooms),
            valve_seconds=self._valve_opening_time or 360,
            sample=lambda: self._flow_sample,
            store=loop_measurement_store(self.hass, self._config_entry.entry_id),
        )
        self._loop_measurement_task = self.hass.async_create_background_task(
            self._async_run_loop_measurement(self.loop_measurement), f"{DOMAIN}_measure_loops"
        )

    async def _async_run_loop_measurement(self, measurement: LoopMeasurement) -> None:
        _LOGGER.info("Measuring the heating loops; this takes about 15 minutes per room.")
        self.schedule_control_heating_loop(force=True)
        try:
            result = await measurement.async_run()
            self._loop_measurement_result = result.as_dict()
            lines = [f"- base (loops never closed): {result.as_dict()['base_lpm']} l/min"]
            lines += [
                f"- {entity_id}: {flow} l/min"
                for entity_id, flow in result.as_dict()["loops_lpm"].items()
            ]
            message = "\n".join(lines)
        except HomeAssistantError as error:
            message = f"The loop measurement stopped: {error}"
            _LOGGER.warning(message)
        finally:
            self.schedule_control_heating_loop(force=True)

        persistent_notification.async_create(
            self.hass,
            message,
            title=f"{self._config_entry.title}: loop flows",
            notification_id=f"{DOMAIN}_{self._config_entry.entry_id}_loop_measurement",
        )
        self.async_write_ha_state()

    async def _async_restore_interrupted_measurement(self) -> None:
        """Load the record of an interrupted measurement; the control loop restores from it."""
        if self.loop_monitor is not None:
            self._interrupted_rooms = await async_load_interrupted(
                loop_measurement_store(self.hass, self._config_entry.entry_id)
            )

    async def _async_retry_interrupted_measurement(self) -> None:
        # Room thermostats on a radio network can take minutes to become available after a start
        if self._interrupted_rooms and not self._measuring_loops:
            self._interrupted_rooms = await async_restore_interrupted(
                self.hass,
                loop_measurement_store(self.hass, self._config_entry.entry_id),
                self._interrupted_rooms,
            )

    # ------------------------------------------------------------------- monitors

    def _complete_daily_summary(self) -> None:
        """Add the boiler's day to a summary that was just closed: flame losses, reheats, issues."""
        summary = self.boiler_stats.yesterday
        if not summary or "flame_losses" in summary:
            return
        summary["flame_losses"] = self._coordinator.flame_losses_last_day
        if self.boiler_diagnostics is not None:
            attributes = self.boiler_diagnostics.attributes
            for key in ("cylinder_reheats_24h", "cylinder_reheats_without_draw_24h"):
                if (value := attributes.get(key)) is not None:
                    summary[key.removesuffix("_24h")] = value
            summary["issues"] = attributes.get("active_issues") or []

    def _update_mould(self) -> None:
        """Feed the mould risk with the temperature and humidity of every room that reports both."""
        rooms: dict[str, tuple[float, float]] = {}
        names: dict[str, str] = {}
        for entity_id in self._rooms:
            state = self.hass.states.get(entity_id)
            if state is None:
                continue
            temperature = float_value(state.attributes.get("current_temperature"))
            humidity = float_value(state.attributes.get("current_humidity"))
            if humidity is None:
                humidity = readings.device_humidity(self.hass, entity_id)
            if temperature is None or humidity is None:
                continue
            rooms[entity_id] = (temperature, humidity)
            names[entity_id] = str(state.attributes.get("friendly_name") or entity_id)

        humidity = self.current_humidity
        if humidity is not None and (temperature := self.native_current_temperature) is not None:
            rooms[self.entity_id] = (temperature, humidity)
            names[self.entity_id] = self.name if isinstance(self.name, str) else self.entity_id

        outdoor, outdoor_humidity = self._weather_air()
        self.airing = airing_advice(rooms, outdoor=outdoor, outdoor_humidity=outdoor_humidity)
        self.mould.update(
            monotonic(),
            dt_util.utcnow().timestamp(),
            rooms=rooms,
            outdoor=self.current_outside_temperature,
        )
        if self.boiler_diagnostics is not None:
            self.boiler_diagnostics.set_mould_risk(
                [names.get(room, room) for room in self.mould.rooms_at_risk],
                self.mould.highest_mean,
            )

    def _update_monitors(self) -> None:
        """Feed the running totals, the loop monitor and the boiler diagnostics."""
        coordinator = self._coordinator
        # During an outage the last readings stay, and a stale flame would count as burning
        if not coordinator.online or not coordinator.flame_reported:
            return

        now = monotonic()
        flame = coordinator.flame_active
        hot_water = coordinator.heating_hot_water
        self._track_heating_demand(now)

        if self._last_hot_water_active and not hot_water:
            self._hot_water_ended_at = now

        if self._rooms:
            # A burn that just ended is judged first: a lost flame is no cut-out
            coordinator.update_flame()
            self.flow_guard.update(
                now,
                flame=flame,
                hot_water=hot_water,
                # Learning only, an ignition is the boiler thermostat's, not a block's
                on_phase=self._block_status == BlockStatus.ON and not self.learn_only,
                loops=self._open_room_loops(),
                flow=coordinator.boiler_temperature,
                return_temperature=coordinator.return_temperature,
                setpoint=min(self.minimum_setpoint_value, coordinator.maximum_setpoint),
                flame_lost=coordinator.flame.last_burn_lost,
            )

        self.efficiency.update(
            now,
            flame=flame,
            hot_water=hot_water,
            exhaust=coordinator.exhaust_temperature,
            return_temperature=coordinator.return_temperature,
        )
        self._last_hot_water_active = hot_water

        on_time = coordinator.flame.latest_on_time_seconds
        settled = (
            flame and not hot_water and on_time is not None and on_time >= SETTLED_BURN_SECONDS
        )

        # What the boiler reports while held at minimum power is its zero point
        reading = float_value(coordinator.relative_modulation_value)
        if settled and reading is not None:
            minimum_level = coordinator.minimum_relative_modulation_value
            self._modulation_scale.observe(reading, minimum_level)
            if self._modulation_capped():
                self._modulation_scale.observe_minimum(reading, minimum_level)

        heat = self._known_heating_power() if flame else None
        gas = None
        if flame:
            gas = self._gas_use()
            if gas is None and heat is not None:
                gas = heat / self._gas_energy_content
        today = dt_util.now().date()
        self.boiler_stats.update(
            now=now,
            flame=flame,
            hot_water=hot_water,
            heat_kw=heat,
            gas_m3_per_hour=gas,
            outdoor=self.current_outside_temperature,
            indoor=self.native_current_temperature,
            hot_water_temperature=coordinator.hot_water_temperature,
            heating_stopped_at=self._heating_stopped_at,
            heating_started_at=self._heating_started_at,
            day=today.isoformat(),
            gas_price=self._gas_price,
            heating_mode=coordinator.heating_mode_active,
            hot_water_mode=coordinator.hot_water_active or hot_water,
        )
        self._complete_daily_summary()
        if self._gas_meter_entity_id is not None:
            self.gas_meter.update(
                today.isoformat(),
                meter_m3=readings.gas_meter_m3(self.hass, self._gas_meter_entity_id),
                estimate_m3=float(self.boiler_stats.totals["gas_m3"]),
            )

        self._flow_sample = self._sample_water_flow(settled=settled, heat=heat)
        self._update_loop_monitor(now)
        self._update_diagnostics(
            now,
            settled=settled and on_time is not None and (on_time >= DIAGNOSTIC_BURN_SECONDS),
            today=today,
        )

    def _track_heating_demand(self, now: float) -> None:
        """Note when heating demand starts and ends: a block or the boiler being asked to heat."""
        device_active = self._coordinator.device_active
        status = self._block_status
        if (self._last_block_status == BlockStatus.ON and status != BlockStatus.ON) or (
            self._last_device_active is True and not device_active
        ):
            self._heating_stopped_at = now
        if (self._last_block_status == BlockStatus.OFF and status == BlockStatus.ON) or (
            self._last_device_active is False and device_active
        ):
            self._heating_started_at = now
        self._last_block_status = status
        self._last_device_active = device_active

    def _sample_water_flow(self, *, settled: bool, heat: float | None) -> float | None:
        coordinator = self._coordinator
        if (
            not settled
            or heat is None
            or coordinator.boiler_temperature is None
            or coordinator.return_temperature is None
        ):
            return None
        sample = estimate_water_flow(
            heat, coordinator.boiler_temperature, coordinator.return_temperature
        )
        if sample is not None:
            self._last_water_flow = sample
            self._water_flow_details = {
                "heat_output_kw": round(heat, 2),
                "flow_return_difference": round(
                    coordinator.boiler_temperature - coordinator.return_temperature, 1
                ),
            }
        return sample

    def _update_loop_monitor(self, now: float) -> None:
        if self.loop_monitor is None:
            return
        room_readings: dict[str, RoomReading] = {}
        for entity_id in self.loop_monitor.rooms:
            state = self.hass.states.get(entity_id)
            if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                continue
            room_readings[entity_id] = RoomReading(
                open=self._wants_heat(state),
                temperature=float_value(state.attributes.get("current_temperature")),
            )
        self.loop_monitor.update(now, room_readings, self._flow_sample)
        self.loop_monitor.water_limited = self.flow_guard.water_limited

    def _update_diagnostics(self, now: float, *, settled: bool, today: Any) -> None:  # noqa: ANN401
        if self.boiler_diagnostics is None:
            return
        coordinator = self._coordinator
        flame = coordinator.flame_active
        hot_water = coordinator.heating_hot_water
        after_hot_water = (
            self._hot_water_ended_at is not None
            and now - self._hot_water_ended_at <= AFTER_HOT_WATER_SECONDS
        )
        share = self._burner_share()
        self.boiler_diagnostics.update(
            now,
            pressure=coordinator.water_pressure,
            fault=coordinator.boiler_fault_reported,
            fault_code=coordinator.boiler_fault_code_reported,
            flame_losses_last_day=coordinator.flame_losses_last_day,
            cylinder_temperature=coordinator.hot_water_temperature,
            water_litres=self._water_meter_litres(),
            exhaust=coordinator.exhaust_temperature,
            return_temperature=coordinator.return_temperature,
            settled_heating_burn=settled,
            today=today,
            flow=coordinator.boiler_temperature,
            heating_burn=flame and not hot_water and not after_hot_water,
            gas_use_ratio=self.boiler_stats.gas_use_ratio,
            near_minimum_power=share is not None and share <= NEAR_MINIMUM_POWER_SHARE,
            system_temperature=(
                coordinator.return_temperature
                if coordinator.return_temperature is not None
                else coordinator.boiler_temperature
            ),
            hot_water=hot_water or after_hot_water,
        )

    @property
    def water_flow(self) -> float | None:
        """The last estimated water flow of a settled space heating burn, in l/min."""
        return self._last_water_flow

    @property
    def current_water_flow(self) -> float | None:
        """The water flow of the settled space heating burn running now, in l/min."""
        return self._flow_sample

    @property
    def water_flow_details(self) -> dict[str, float | None]:
        return self._water_flow_details

    # ------------------------------------------------------------- user requests

    async def async_set_heater_state(self, state: DeviceState) -> None:
        """Switch the boiler's heating, waiting for the room valves to open first."""
        if state == DeviceState.ON:
            if not self.valves_open:
                if self._coordinator.device_active:
                    _LOGGER.info("Room valves closed while heating. Turning off.")
                    await self._coordinator.async_set_heater_state(DeviceState.OFF)
                return
            if self._coordinator.device_active:
                return
            if (remaining := self._valve_opening_remaining()) > 0:
                if not self._valve_wait_logged:
                    _LOGGER.info(
                        "Waiting %.0fs for the valves to open before lighting the boiler.",
                        remaining,
                    )
                    self._valve_wait_logged = True
                return
            self._valve_wait_logged = False
        elif not self._coordinator.device_active:
            return

        await self._coordinator.async_set_heater_state(state)

    @override
    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        # A temperature of a preset selects it
        for preset, value in self._presets.items():
            if value == float(temperature):
                await self.async_set_preset_mode(preset)
                return
        self._attr_preset_mode = PRESET_NONE
        await self.async_set_target_temperature(float(temperature))

    @override
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.HEAT:
            if self.hvac_mode != HVACMode.HEAT:
                self._last_control_at = dt_util.utcnow()
            self._attr_hvac_mode = HVACMode.HEAT
            # The normal control takes the frost protection over
            self._frost_active = False
        elif hvac_mode == HVACMode.OFF:
            await self.async_cancel_calibration()
            if self._loop_measurement_task is not None:
                self._loop_measurement_task.cancel()
                self._loop_measurement_task = None
            async with self._control_lock:
                self._attr_hvac_mode = HVACMode.OFF
                self._block_status = BlockStatus.OFF
                await self.async_set_heater_state(DeviceState.OFF)
                await self._coordinator.async_release_control()
        else:
            _LOGGER.error("Unrecognized hvac mode: %s", hvac_mode)
            return

        self.async_write_ha_state()
        self.schedule_control_heating_loop()

    @override
    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if self.preset_modes is None or preset_mode not in self.preset_modes:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unsupported_preset_mode",
                translation_placeholders={
                    "preset_mode": preset_mode,
                    "preset_modes": ", ".join(self.preset_modes or []),
                },
            )
        if preset_mode == self._attr_preset_mode:
            return

        if preset_mode == PRESET_NONE:
            self._attr_preset_mode = PRESET_NONE
            if self._pre_custom_temperature is None:
                self.async_write_ha_state()
            else:
                await self.async_set_target_temperature(self._pre_custom_temperature)
            return

        # The own target is kept for when no preset is chosen again
        if self._attr_preset_mode == PRESET_NONE:
            self._pre_custom_temperature = self.native_target_temperature
        self._attr_preset_mode = preset_mode
        await self.async_set_target_temperature(self._presets[preset_mode])

    async def async_set_target_temperature(
        self, temperature: float, *, cascade: bool = True
    ) -> None:
        if self.native_target_temperature == temperature:
            return
        self._attr_native_target_temperature = temperature
        if cascade and self._push_setpoint_to_thermostat:
            await self._coordinator.async_set_control_thermostat_setpoint(temperature)
        self.async_write_ha_state()
        self.schedule_control_heating_loop(force=True)
