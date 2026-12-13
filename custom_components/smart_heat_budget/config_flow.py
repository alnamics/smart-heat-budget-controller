"""The setup and settings screens."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import TYPE_CHECKING, Any, override

import probatio as vol
from homeassistant import config_entries
from homeassistant.components import (
    binary_sensor,
    climate,
    input_boolean,
    sensor,
    switch,
    valve,
    weather,
)
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry, selector
from homeassistant.helpers.selector import SelectOptionDict, SelectSelectorMode
from probatio import Marker
from pyotgw import OpenThermGateway

from .const import (
    CONF_ACTIVITY_TEMPERATURE,
    CONF_AWAY_TEMPERATURE,
    CONF_BLOCK_SETPOINT_AUTO,
    CONF_BOILER_ANTI_CYCLING_TIME,
    CONF_CALIBRATION_FLAME_TIMEOUT,
    CONF_CALIBRATION_PLATEAU_TIMEOUT,
    CONF_CLIMATE_VALVE_OFFSET,
    CONF_COMFORT_SCHEDULE_ENTITY_ID,
    CONF_COMFORT_TEMPERATURE,
    CONF_CONDENSING_BOILER,
    CONF_DEFAULT_HVAC_MODE,
    CONF_DEVICE,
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
    CONF_LEARN_ONLY,
    CONF_LEGIONELLA_DAY,
    CONF_LEGIONELLA_TIME,
    CONF_MANUFACTURER,
    CONF_MAXIMUM_CONSUMPTION,
    CONF_MAXIMUM_RELATIVE_MODULATION,
    CONF_MAXIMUM_SETPOINT,
    CONF_MINIMUM_CONSUMPTION,
    CONF_MINIMUM_SETPOINT,
    CONF_MODE,
    CONF_MQTT_TOPIC,
    CONF_NAME,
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
    CONF_WINDOW_SENSORS,
    DEFAULT_MAXIMUM_SETPOINT,
    DOMAIN,
    LEGIONELLA_OFF,
    MAXIMUM_SETPOINT,
    MINIMUM_SETPOINT,
    MODE_ESPHOME,
    MODE_MQTT_EMS,
    MODE_MQTT_OPENTHERM,
    MODE_SERIAL,
    MODE_SWITCH,
    OPTIONS_DEFAULTS,
)
from .coordinator_factory import CoordinatorFactory
from .helpers import convert_time_str_to_seconds
from .manufacturer import MANUFACTURERS, ManufacturerFactory
from .overshoot_protection import PLATEAU_WINDOW, CalibrationError, create_overshoot_protection
from .validators import valid_serial_device

if TYPE_CHECKING:
    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
    from homeassistant.helpers.service_info.mqtt import MqttServiceInfo

    from .coordinator import BoilerCoordinator

DEFAULT_NAME = "Heating"
# A block's setpoint suggested before any calibration
DEFAULT_MINIMUM_SETPOINT = 35

_LOGGER = logging.getLogger(__name__)


def _choice(
    key: str, values: list[str], mode: SelectSelectorMode = SelectSelectorMode.DROPDOWN
) -> Any:  # noqa: ANN401
    """Return a drop-down whose labels come from the translations (selector.<key>)."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[str(value) for value in values], translation_key=key, mode=mode
        )
    )


def _number(minimum: float, maximum: float, step: float, unit: str | None = None) -> Any:  # noqa: ANN401
    """Return a number typed into a box, with its unit."""
    config = selector.NumberSelectorConfig(
        min=minimum, max=maximum, step=step, mode=selector.NumberSelectorMode.BOX
    )
    if unit is not None:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def _entity(domain: str | list[str], **config: Any) -> Any:  # noqa: ANN401
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=domain, **config))


class HeatBudgetFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up the boiler connection, the sensors, the rooms and the block's setpoint."""

    VERSION = 1

    calibration: asyncio.Task[float | None] | None = None

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        self.options: dict[str, Any] = {}
        self.errors: dict[str, str] = {}
        self.config_entry: ConfigEntry | None = None
        self.calibration_error: CalibrationError | None = None

    @override
    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> HeatBudgetOptionsFlowHandler:
        return HeatBudgetOptionsFlowHandler()

    @override
    @callback
    def async_remove(self) -> None:
        if self.calibration is not None:
            self.calibration.cancel()

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="user", menu_options=["mosquitto", "esphome", "serial", "switch"]
        )

    @override
    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        _LOGGER.debug("Discovered OTGW at [socket://%s]", discovery_info.hostname)
        self.data[CONF_DEVICE] = f"socket://{discovery_info.hostname}:25238"
        await self.async_set_unique_id(discovery_info.hostname)

        # The OTGW hostname doubles as the MQTT device id, so only serial entries take DHCP updates
        entry = self.hass.config_entries.async_entry_for_domain_unique_id(
            DOMAIN, discovery_info.hostname
        )
        self._abort_if_unique_id_configured(
            updates=self.data if entry is None or entry.data.get(CONF_MODE) == MODE_SERIAL else None
        )
        return await self.async_step_serial()

    @override
    async def async_step_mqtt(self, discovery_info: MqttServiceInfo) -> ConfigFlowResult:
        _LOGGER.debug("Discovered MQTT at [mqtt://%s]", discovery_info.topic)
        topic_mapping = {
            "ems-esp/": (MODE_MQTT_EMS, "ems-esp", self.async_step_mosquitto_ems),
            "OTGW/": (
                MODE_MQTT_OPENTHERM,
                discovery_info.topic[11:],
                self.async_step_mosquitto_opentherm,
            ),
        }
        for prefix, (mode, device_id, step_method) in topic_mapping.items():
            if discovery_info.topic.startswith(prefix):
                self.data[CONF_MODE] = mode
                self.data[CONF_DEVICE] = device_id
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured(updates=self.data)
                return await step_method()

        _LOGGER.error("Unsupported MQTT topic format: %s", discovery_info.topic)
        return self.async_abort(reason="unsupported_gateway")

    async def async_step_mosquitto(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self.data.update(user_input)
            if self.data[CONF_MODE] == MODE_MQTT_OPENTHERM:
                return await self.async_step_mosquitto_opentherm()
            return await self.async_step_mosquitto_ems()

        return self.async_show_form(
            step_id="mosquitto",
            last_step=False,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MODE): _choice(
                        "mqtt_mode", [MODE_MQTT_OPENTHERM, MODE_MQTT_EMS]
                    ),
                }
            ),
        )

    async def async_step_mosquitto_opentherm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self.data.update(user_input)
            return await self.async_step_sensors()
        return self._create_mqtt_form("mosquitto_opentherm", "OTGW", "otgw-XXXXXXXXXXXX")

    async def async_step_mosquitto_ems(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self.data.update(user_input)
            self.data[CONF_DEVICE] = "ems-esp"
            return await self.async_step_sensors()
        return self._create_mqtt_form("mosquitto_ems", "ems-esp")

    async def async_step_esphome(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self.data.update(user_input)
            self.data[CONF_MODE] = MODE_ESPHOME
            return await self.async_step_sensors()

        return self.async_show_form(
            step_id="esphome",
            last_step=False,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                    vol.Required(
                        CONF_DEVICE, default=self.data.get(CONF_DEVICE)
                    ): selector.DeviceSelector(
                        selector.DeviceSelectorConfig(integration="esphome")
                    ),
                }
            ),
        )

    async def async_step_serial(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self.data.update(user_input)
            self.data[CONF_MODE] = MODE_SERIAL
            if not valid_serial_device(self.data[CONF_DEVICE]):
                errors["base"] = "invalid_device"
            elif not await self._async_gateway_answers(self.data[CONF_DEVICE]):
                errors["base"] = "connection"
            else:
                return await self.async_step_sensors()

        example_device = "socket://otgw.local:25238"
        return self.async_show_form(
            step_id="serial",
            last_step=False,
            errors=errors,
            description_placeholders={"example_device": example_device},
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=self.data.get(CONF_NAME, DEFAULT_NAME)): str,
                    vol.Required(
                        CONF_DEVICE, default=self.data.get(CONF_DEVICE, example_device)
                    ): str,
                }
            ),
        )

    async def _async_gateway_answers(self, device: str) -> bool:
        gateway = OpenThermGateway()
        try:
            connected = await asyncio.wait_for(gateway.connection.connect(port=device), timeout=5)
        except TimeoutError:
            connected = False
        if connected:
            await gateway.disconnect()
        return bool(connected)

    async def async_step_switch(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self.data.update(user_input)
            self.data[CONF_MODE] = MODE_SWITCH
            return await self.async_step_sensors()

        return self.async_show_form(
            step_id="switch",
            last_step=False,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                    vol.Required(CONF_DEVICE): _entity(
                        [switch.DOMAIN, valve.DOMAIN, input_boolean.DOMAIN]
                    ),
                    vol.Required(CONF_MINIMUM_SETPOINT, default=50): _number(10, 100, 1, "°C"),
                }
            ),
        )

    async def async_step_reconfigure(
        self, _user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        self.config_entry = self._get_reconfigure_entry()
        self.data = self.config_entry.data.copy()
        if CONF_MINIMUM_SETPOINT in self.config_entry.options:
            self.data[CONF_MINIMUM_SETPOINT] = self.config_entry.options[CONF_MINIMUM_SETPOINT]
        return await self.async_step_sensors()

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self.config_entry is None:
            await self.async_set_unique_id(self.data[CONF_DEVICE], raise_on_progress=False)
            self._abort_if_unique_id_configured()

        if user_input is not None:
            self.data.update(user_input)
            if user_input.get(CONF_HUMIDITY_SENSOR_ENTITY_ID) is None:
                self.data[CONF_HUMIDITY_SENSOR_ENTITY_ID] = None
            return await self.async_step_house()

        return self.async_show_form(
            last_step=False,
            step_id="sensors",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_INSIDE_SENSOR_ENTITY_ID): _entity(
                            sensor.DOMAIN, device_class=[sensor.SensorDeviceClass.TEMPERATURE]
                        ),
                        vol.Required(CONF_OUTSIDE_SENSOR_ENTITY_ID): _entity(
                            [sensor.DOMAIN, weather.DOMAIN], multiple=True
                        ),
                        vol.Optional(CONF_HUMIDITY_SENSOR_ENTITY_ID): _entity(
                            sensor.DOMAIN, device_class=[sensor.SensorDeviceClass.HUMIDITY]
                        ),
                    }
                ),
                self.data,
            ),
        )

    async def async_step_house(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Set what the heat budget starts from, and whether it controls at once."""
        if user_input is not None:
            self.options.update(user_input)
            return await self.async_step_rooms()

        options = {
            **OPTIONS_DEFAULTS,
            **(self.config_entry.options if self.config_entry is not None else {}),
            **self.options,
        }
        return self.async_show_form(
            last_step=False,
            step_id="house",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_FLOOR_AREA, default=options[CONF_FLOOR_AREA]): _number(
                        0, 1000, 1, "m²"
                    ),
                    vol.Required(
                        CONF_INITIAL_HEAT_LOSS, default=options[CONF_INITIAL_HEAT_LOSS]
                    ): _number(0, 600, 1, "W/K"),
                    vol.Required(
                        CONF_INITIAL_HEAT_CAPACITY, default=options[CONF_INITIAL_HEAT_CAPACITY]
                    ): _number(0, 50, 0.5, "kWh/K"),
                    vol.Required(CONF_LEARN_ONLY, default=bool(options[CONF_LEARN_ONLY])): bool,
                }
            ),
        )

    async def async_step_rooms(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the thermostat to follow and the room thermostats that open the loops."""
        if user_input is not None:
            self.data.update(user_input)
            self.data.setdefault(CONF_ROOMS, [])
            if user_input.get(CONF_THERMOSTAT) is None:
                self.data[CONF_THERMOSTAT] = None
            if self.data[CONF_MODE] != MODE_SWITCH:
                return await self.async_step_calibrate_system()
            return await self.async_step_finish()

        return self.async_show_form(
            last_step=False,
            step_id="rooms",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Optional(CONF_THERMOSTAT): _entity(climate.DOMAIN),
                        vol.Optional(CONF_ROOMS): _entity(climate.DOMAIN, multiple=True),
                    }
                ),
                self.data,
            ),
        )

    async def async_step_calibrate_system(
        self, _user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="calibrate_system",
            menu_options=["maximum_setpoint", "overshoot_protection", "calibrate"],
        )

    async def async_step_maximum_setpoint(
        self, _user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Burn the blocks at the maximum flow temperature; following the burns brings it down.

        With the modulation held at its minimum the boiler cannot heat the water past the flow
        it settles at, so the highest setpoint is safe, and long block burns well below it lower
        it step by step.
        """
        options = self.config_entry.options if self.config_entry else {}
        self._set_minimum_setpoint(
            float(options.get(CONF_MAXIMUM_SETPOINT, DEFAULT_MAXIMUM_SETPOINT))
        )
        return await self.async_step_manufacturer()

    async def async_step_calibrate(
        self, _user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if started := self.calibration is None:
            self.calibration_error = None
            entry = self.config_entry
            if entry is not None and entry.state is ConfigEntryState.LOADED:
                if entry.runtime_data.climate.calibration is not None:
                    return self.async_abort(reason="already_in_progress")
                self.calibration = entry.async_create_background_task(
                    self.hass, self._async_calibrate(), f"{DOMAIN}_calibration"
                )
            else:
                self.calibration = self.hass.async_create_background_task(
                    self._async_calibrate(), f"{DOMAIN}_calibration"
                )

        if started or not self.calibration.done():
            return self.async_show_progress(
                step_id="calibrate", progress_task=self.calibration, progress_action="calibration"
            )

        calibration, self.calibration = self.calibration, None
        if calibration.cancelled():
            value = None
        elif (error := calibration.exception()) is not None:
            _LOGGER.error("The calibration failed", exc_info=error)
            value = None
        else:
            value = calibration.result()

        if value is None:
            return self.async_show_progress_done(next_step_id="overshoot_protection")

        self._set_minimum_setpoint(value)
        return self.async_show_progress_done(next_step_id="calibrated")

    async def _async_calibrate(self) -> float | None:
        """Calibrate with the loaded entry's coordinator, or a temporary one during setup."""
        entry = self.config_entry
        loaded = entry is not None and entry.state is ConfigEntryState.LOADED
        climate_entity = entry.runtime_data.climate if entry is not None and loaded else None
        coordinator = (
            entry.runtime_data.coordinator
            if entry is not None and loaded
            else await self.async_create_coordinator()
        )
        options = entry.options if entry is not None else {}
        maximum_setpoint = float(options.get(CONF_MAXIMUM_SETPOINT, DEFAULT_MAXIMUM_SETPOINT))

        try:
            if climate_entity is None:
                await coordinator.async_setup()
                await coordinator.async_added_to_hass()

            async with (
                climate_entity.async_calibrating()
                if climate_entity is not None
                else contextlib.nullcontext()
            ):
                return (
                    await create_overshoot_protection(
                        coordinator, maximum_setpoint, options
                    ).calculate()
                ).value
        except CalibrationError as error:
            self.calibration_error = error
            return None
        finally:
            if climate_entity is None:
                await coordinator.async_will_remove_from_hass()

    async def async_step_calibrated(
        self, _user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="calibrated",
            description_placeholders={
                CONF_MINIMUM_SETPOINT: str(self.data.get(CONF_MINIMUM_SETPOINT))
            },
            menu_options=["calibrate", "manufacturer"],
        )

    async def async_step_overshoot_protection(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set the block's setpoint by hand, or take the value a failed calibration reached."""
        errors = {"base": "unable_to_calibrate"} if self.calibration_error is not None else {}
        default = self.data.get(CONF_MINIMUM_SETPOINT, DEFAULT_MINIMUM_SETPOINT)
        if self.calibration_error is not None and self.calibration_error.value is not None:
            default = self.calibration_error.value

        if user_input is not None:
            options = self.config_entry.options if self.config_entry else {}
            maximum = float(options.get(CONF_MAXIMUM_SETPOINT, DEFAULT_MAXIMUM_SETPOINT))
            if user_input[CONF_MINIMUM_SETPOINT] > maximum:
                errors = {CONF_MINIMUM_SETPOINT: "maximum_setpoint_below_minimum_setpoint"}
            else:
                self._set_minimum_setpoint(user_input[CONF_MINIMUM_SETPOINT])
                return await self.async_step_manufacturer()

        return self.async_show_form(
            last_step=False,
            errors=errors,
            step_id="overshoot_protection",
            description_placeholders={
                "reason": self.calibration_error.reason
                if self.calibration_error is not None
                else ""
            },
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MINIMUM_SETPOINT, default=default): _number(
                        MINIMUM_SETPOINT, MAXIMUM_SETPOINT, 0.5, "°C"
                    ),
                }
            ),
        )

    async def async_step_manufacturer(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self.data.update(user_input)
            return await self.async_step_finish()

        coordinator = await self.async_create_coordinator()
        try:
            # The stored member id is enough to suggest a manufacturer while the gateway is away
            with contextlib.suppress(ConfigEntryNotReady):
                await coordinator.async_setup()
            manufacturers = (
                ManufacturerFactory.resolve_by_member_id(coordinator.member_id)
                if coordinator.member_id is not None
                else []
            )
            default = type(manufacturers[0]).__name__ if manufacturers else vol.UNDEFINED
        finally:
            await coordinator.async_will_remove_from_hass()

        options = [
            SelectOptionDict(value=name, label=manufacturer.friendly_name)
            for name in MANUFACTURERS
            if (manufacturer := ManufacturerFactory.resolve_by_name(name)) is not None
        ]
        return self.async_show_form(
            last_step=True,
            step_id="manufacturer",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_MANUFACTURER, default=self.data.get(CONF_MANUFACTURER) or default
                    ): selector.SelectSelector(selector.SelectSelectorConfig(options=options))
                }
            ),
        )

    async def async_step_finish(
        self, _user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self.config_entry is not None:
            return self.async_update_reload_and_abort(
                data=self.data,
                options={**self.config_entry.options, **self.options},
                entry=self.config_entry,
                title=self.data[CONF_NAME],
                reason="reconfigure_successful",
            )
        return self.async_create_entry(
            title=self.data[CONF_NAME], data=self.data, options=self.options
        )

    async def async_create_coordinator(self) -> BoilerCoordinator:
        return CoordinatorFactory().resolve(
            hass=self.hass, data=self.data, mode=self.data[CONF_MODE], device=self.data[CONF_DEVICE]
        )

    def _create_mqtt_form(
        self, step_id: str, default_topic: str | None = None, default_device: str | None = None
    ) -> ConfigFlowResult:
        schema: dict[Marker, Any] = {vol.Required(CONF_NAME, default=DEFAULT_NAME): str}
        if default_topic is not None and not self.data.get(CONF_MQTT_TOPIC):
            schema[vol.Required(CONF_MQTT_TOPIC, default=default_topic)] = str
        if default_device is not None and not self.data.get(CONF_DEVICE):
            schema[vol.Required(CONF_DEVICE, default=default_device)] = str
        return self.async_show_form(
            step_id=step_id, last_step=False, data_schema=vol.Schema(schema)
        )

    def _set_minimum_setpoint(self, value: float) -> None:
        self.data[CONF_MINIMUM_SETPOINT] = value
        self.options[CONF_MINIMUM_SETPOINT] = value


class HeatBudgetOptionsFlowHandler(OptionsFlowWithReload):
    """The settings, grouped by what they are about."""

    async def async_step_init(self, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        menu = ["general", "presets", "heat_budget", "rooms_and_windows"]
        if self._takes_setpoint:
            menu += ["hot_water", "presence"]
        menu.append("boiler")
        return self.async_show_menu(step_id="init", menu_options=menu)

    @property
    def _takes_setpoint(self) -> bool:
        """Whether the boiler takes a flow setpoint (everything but a plain switch)."""
        return bool(self.config_entry.data.get(CONF_MODE) != MODE_SWITCH)

    @property
    def _opentherm(self) -> bool:
        """Whether the gateway reports modulation and takes a maximum modulation."""
        return self.config_entry.data.get(CONF_MODE) in (MODE_MQTT_OPENTHERM, MODE_SERIAL)

    def _options(self) -> dict[str, Any]:
        return {**OPTIONS_DEFAULTS, **self.config_entry.options}

    @staticmethod
    def _optional(key: str, options: dict[str, Any]) -> vol.Optional:
        return vol.Optional(key, description={"suggested_value": options.get(key)})

    async def _save(
        self,
        user_input: dict[str, Any],
        cleared: tuple[str, ...] = (),
        cleared_lists: tuple[str, ...] = (),
    ) -> ConfigFlowResult:
        # A cleared optional entity is left out of the input, which would keep the old one
        for key in cleared:
            user_input.setdefault(key, None)
        for key in cleared_lists:
            user_input.setdefault(key, [])
        advanced = user_input.pop("advanced", {})
        return self.async_create_entry(data={**self.config_entry.options, **user_input, **advanced})

    async def async_step_general(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            advanced = user_input.get("advanced", {})
            flame = convert_time_str_to_seconds(
                advanced.get(
                    CONF_CALIBRATION_FLAME_TIMEOUT, OPTIONS_DEFAULTS[CONF_CALIBRATION_FLAME_TIMEOUT]
                )
            )
            plateau = convert_time_str_to_seconds(
                advanced.get(
                    CONF_CALIBRATION_PLATEAU_TIMEOUT,
                    OPTIONS_DEFAULTS[CONF_CALIBRATION_PLATEAU_TIMEOUT],
                )
            )
            if user_input[CONF_MAXIMUM_SETPOINT] < user_input.get(
                CONF_MINIMUM_SETPOINT, MINIMUM_SETPOINT
            ):
                errors[CONF_MAXIMUM_SETPOINT] = "maximum_setpoint_below_minimum_setpoint"
            elif flame == 0 or plateau < PLATEAU_WINDOW.total_seconds():
                errors["base"] = "calibration_timeout"
            else:
                return await self._save(user_input)

        options = self._options()
        schema: dict[Marker, Any] = {
            vol.Required(CONF_LEARN_ONLY, default=options[CONF_LEARN_ONLY]): bool,
            vol.Required(CONF_MAXIMUM_SETPOINT, default=options[CONF_MAXIMUM_SETPOINT]): _number(
                25, 70, 1, "°C"
            ),
        }
        if self._takes_setpoint:
            minimum = self.config_entry.options.get(
                CONF_MINIMUM_SETPOINT, self.config_entry.data.get(CONF_MINIMUM_SETPOINT)
            )
            schema[
                vol.Required(
                    CONF_MINIMUM_SETPOINT,
                    default=float(minimum if minimum is not None else DEFAULT_MINIMUM_SETPOINT),
                )
            ] = _number(MINIMUM_SETPOINT, MAXIMUM_SETPOINT, 0.5, "°C")
            schema[
                vol.Required(CONF_BLOCK_SETPOINT_AUTO, default=options[CONF_BLOCK_SETPOINT_AUTO])
            ] = bool
        schema[vol.Required(CONF_DEFAULT_HVAC_MODE, default=options[CONF_DEFAULT_HVAC_MODE])] = (
            _choice("default_hvac_mode", [climate.HVACMode.HEAT, climate.HVACMode.OFF])
        )
        if self._takes_setpoint:
            schema[
                vol.Required(
                    CONF_FROST_PROTECTION_TEMPERATURE,
                    default=options[CONF_FROST_PROTECTION_TEMPERATURE],
                )
            ] = _number(0, 15, 0.5, "°C")
        schema[
            vol.Required(CONF_SENSOR_MAX_VALUE_AGE, default=options[CONF_SENSOR_MAX_VALUE_AGE])
        ] = selector.TimeSelector()

        advanced: dict[Marker, Any] = {
            vol.Required(
                CONF_TARGET_TEMPERATURE_STEP, default=options[CONF_TARGET_TEMPERATURE_STEP]
            ): _number(0.1, 1, 0.05, "°C"),
            vol.Required(
                CONF_CALIBRATION_FLAME_TIMEOUT, default=options[CONF_CALIBRATION_FLAME_TIMEOUT]
            ): selector.TimeSelector(),
            vol.Required(
                CONF_CALIBRATION_PLATEAU_TIMEOUT, default=options[CONF_CALIBRATION_PLATEAU_TIMEOUT]
            ): selector.TimeSelector(),
        }
        if self._opentherm:
            advanced[
                vol.Required(
                    CONF_MAXIMUM_RELATIVE_MODULATION,
                    default=options[CONF_MAXIMUM_RELATIVE_MODULATION],
                )
            ] = _number(0, 100, 1, "%")
        schema[vol.Required("advanced")] = section(vol.Schema(advanced), {"collapsed": True})

        return self.async_show_form(
            step_id="general", data_schema=vol.Schema(schema), errors=errors
        )

    async def async_step_presets(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return await self._save(user_input)

        options = self._options()
        schema: dict[Marker, Any] = {
            vol.Required(key, default=options[key]): _number(5, 35, 0.5, "°C")
            for key in (
                CONF_ACTIVITY_TEMPERATURE,
                CONF_AWAY_TEMPERATURE,
                CONF_SLEEP_TEMPERATURE,
                CONF_HOME_TEMPERATURE,
                CONF_COMFORT_TEMPERATURE,
            )
        }
        schema[
            vol.Required(
                CONF_PUSH_SETPOINT_TO_THERMOSTAT, default=options[CONF_PUSH_SETPOINT_TO_THERMOSTAT]
            )
        ] = bool
        return self.async_show_form(step_id="presets", data_schema=vol.Schema(schema))

    async def async_step_heat_budget(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return await self._save(
                user_input,
                (
                    CONF_WEATHER_FORECAST_ENTITY_ID,
                    CONF_COMFORT_SCHEDULE_ENTITY_ID,
                    CONF_ELECTRIC_POWER_ENTITY_ID,
                ),
                (CONF_OUTSIDE_POWER_ENTITY_IDS,),
            )

        options = self._options()
        schema: dict[Marker, Any] = {
            vol.Required(CONF_FLOOR_AREA, default=options[CONF_FLOOR_AREA]): _number(
                0, 1000, 1, "m²"
            ),
            vol.Required(CONF_INITIAL_HEAT_LOSS, default=options[CONF_INITIAL_HEAT_LOSS]): _number(
                0, 600, 1, "W/K"
            ),
            vol.Required(
                CONF_INITIAL_HEAT_CAPACITY, default=options[CONF_INITIAL_HEAT_CAPACITY]
            ): _number(0, 50, 0.5, "kWh/K"),
            self._optional(CONF_ELECTRIC_POWER_ENTITY_ID, options): _entity(
                "sensor", device_class="power"
            ),
            self._optional(CONF_OUTSIDE_POWER_ENTITY_IDS, options): _entity(
                "sensor", device_class="power", multiple=True
            ),
            vol.Required(
                CONF_OUTSIDE_POWER_THRESHOLD, default=options[CONF_OUTSIDE_POWER_THRESHOLD]
            ): _number(0, 50, 0.5, "kW"),
            self._optional(CONF_WEATHER_FORECAST_ENTITY_ID, options): _entity("weather"),
            vol.Required(
                CONF_HEAT_BUDGET_FORECAST_HOURS, default=options[CONF_HEAT_BUDGET_FORECAST_HOURS]
            ): _number(1, 12, 1, "h"),
            self._optional(CONF_COMFORT_SCHEDULE_ENTITY_ID, options): _entity("schedule"),
            vol.Required(
                CONF_SETBACK_TEMPERATURE, default=options[CONF_SETBACK_TEMPERATURE]
            ): _number(0, 3, 0.5, "°C"),
            vol.Required(
                CONF_WARM_WEATHER_SHUTDOWN, default=options[CONF_WARM_WEATHER_SHUTDOWN]
            ): _number(0, 25, 0.5, "°C"),
            vol.Required("advanced"): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_HEAT_LOSS_COEFFICIENT, default=options[CONF_HEAT_LOSS_COEFFICIENT]
                        ): _number(0, 600, 5, "W/K"),
                        vol.Required(
                            CONF_HEAT_CAPACITY, default=options[CONF_HEAT_CAPACITY]
                        ): _number(0, 50, 0.5, "kWh/K"),
                        vol.Required(
                            CONF_HEAT_BUDGET_PERIOD, default=str(options[CONF_HEAT_BUDGET_PERIOD])
                        ): _choice("heat_budget_period", ["30", "60", "90", "120"]),
                        vol.Required(
                            CONF_HEAT_BUDGET_MINIMUM_BURN,
                            default=options[CONF_HEAT_BUDGET_MINIMUM_BURN],
                        ): selector.TimeSelector(),
                    }
                ),
                {"collapsed": True},
            ),
        }
        return self.async_show_form(step_id="heat_budget", data_schema=vol.Schema(schema))

    async def async_step_rooms_and_windows(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return await self._save(user_input, cleared_lists=(CONF_WINDOW_SENSORS,))

        options = self._options()
        entities = entity_registry.async_get(self.hass)
        window_id = entities.async_get_entity_id(
            binary_sensor.DOMAIN, DOMAIN, f"{self.config_entry.entry_id}-window-sensor"
        )
        schema: dict[Marker, Any] = {
            vol.Required(CONF_VALVE_OPENING_TIME, default=options[CONF_VALVE_OPENING_TIME]): (
                selector.TimeSelector()
            ),
            vol.Required(CONF_CLIMATE_VALVE_OFFSET, default=options[CONF_CLIMATE_VALVE_OFFSET]): (
                _number(-1, 1, 0.1, "°C")
            ),
            self._optional(CONF_WINDOW_SENSORS, options): _entity(
                binary_sensor.DOMAIN,
                multiple=True,
                exclude_entities=[window_id] if window_id is not None else [],
                device_class=[
                    binary_sensor.BinarySensorDeviceClass.DOOR,
                    binary_sensor.BinarySensorDeviceClass.WINDOW,
                    binary_sensor.BinarySensorDeviceClass.GARAGE_DOOR,
                ],
            ),
            vol.Required(
                CONF_WINDOW_MINIMUM_OPEN_TIME, default=options[CONF_WINDOW_MINIMUM_OPEN_TIME]
            ): selector.TimeSelector(),
            vol.Required(CONF_WINDOW_DETECTION, default=options[CONF_WINDOW_DETECTION]): bool,
        }
        if self._takes_setpoint:
            schema[
                vol.Required(CONF_FLOW_WAIT_MINUTES, default=options[CONF_FLOW_WAIT_MINUTES])
            ] = _number(0, 120, 5, "min")
        return self.async_show_form(step_id="rooms_and_windows", data_schema=vol.Schema(schema))

    async def async_step_boiler(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return await self._save(
                user_input,
                (CONF_GAS_METER_ENTITY_ID, CONF_LAST_SERVICE_DATE)
                if self._takes_setpoint
                else (CONF_GAS_METER_ENTITY_ID,),
            )

        options = self._options()
        schema: dict[Marker, Any] = {}
        if self._takes_setpoint:
            # Only a boiler that takes a setpoint can idle with heating enabled
            schema[
                vol.Required(
                    CONF_KEEP_HEATING_BETWEEN_BLOCKS,
                    default=options[CONF_KEEP_HEATING_BETWEEN_BLOCKS],
                )
            ] = bool
            schema[
                vol.Required(
                    CONF_HOT_WATER_RELIGHT_MARGIN, default=options[CONF_HOT_WATER_RELIGHT_MARGIN]
                )
            ] = _number(0, 25, 1, "K")
        schema[
            vol.Required(
                CONF_BOILER_ANTI_CYCLING_TIME, default=options[CONF_BOILER_ANTI_CYCLING_TIME]
            )
        ] = selector.TimeSelector()
        if self._takes_setpoint:
            schema[
                vol.Required(
                    CONF_SCREED_MAXIMUM_TEMPERATURE,
                    default=options[CONF_SCREED_MAXIMUM_TEMPERATURE],
                )
            ] = _number(0, 70, 1, "°C")
            schema[
                vol.Required(CONF_CONDENSING_BOILER, default=options[CONF_CONDENSING_BOILER])
            ] = bool
        if self._opentherm:
            schema[
                vol.Required(CONF_MINIMUM_CONSUMPTION, default=options[CONF_MINIMUM_CONSUMPTION])
            ] = _number(0, 8, 0.01, "m³/h")
            schema[
                vol.Required(CONF_MAXIMUM_CONSUMPTION, default=options[CONF_MAXIMUM_CONSUMPTION])
            ] = _number(0, 8, 0.01, "m³/h")
            schema[
                vol.Required(CONF_GAS_ENERGY_CONTENT, default=options[CONF_GAS_ENERGY_CONTENT])
            ] = _number(5, 30, 0.1, "kWh/m³")
        schema[self._optional(CONF_GAS_METER_ENTITY_ID, options)] = _entity(
            "sensor", device_class="gas"
        )
        if self._takes_setpoint:
            schema[vol.Required(CONF_GAS_PRICE, default=options[CONF_GAS_PRICE])] = _number(
                0, 50, 0.01
            )
            schema[self._optional(CONF_LAST_SERVICE_DATE, options)] = selector.DateSelector()
            schema[vol.Required(CONF_SERVICE_INTERVAL, default=options[CONF_SERVICE_INTERVAL])] = (
                _number(1, 36, 1)
            )
        return self.async_show_form(step_id="boiler", data_schema=vol.Schema(schema))

    async def async_step_hot_water(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return await self._save(
                user_input, (CONF_HOT_WATER_SCHEDULE_ENTITY_ID, CONF_WATER_METER_ENTITY_ID)
            )

        options = self._options()
        schema: dict[Marker, Any] = {
            vol.Required(
                CONF_HOT_WATER_COMFORT_TEMPERATURE,
                default=options[CONF_HOT_WATER_COMFORT_TEMPERATURE],
            ): _number(0, 65, 1, "°C"),
            vol.Required(
                CONF_HOT_WATER_ECO_TEMPERATURE, default=options[CONF_HOT_WATER_ECO_TEMPERATURE]
            ): _number(0, 65, 1, "°C"),
            self._optional(CONF_HOT_WATER_SCHEDULE_ENTITY_ID, options): _entity("schedule"),
            self._optional(CONF_WATER_METER_ENTITY_ID, options): _entity(
                "sensor", device_class="water"
            ),
            vol.Required(CONF_LEGIONELLA_DAY, default=options[CONF_LEGIONELLA_DAY]): _choice(
                "legionella_day", [LEGIONELLA_OFF, *(str(day) for day in range(7))]
            ),
            vol.Required(
                CONF_LEGIONELLA_TIME, default=options[CONF_LEGIONELLA_TIME]
            ): selector.TimeSelector(),
        }
        return self.async_show_form(step_id="hot_water", data_schema=vol.Schema(schema))

    async def async_step_presence(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return await self._save(
                user_input,
                (CONF_PROXIMITY_ENTITY_ID, CONF_OUTSIDE_HUMIDITY_ENTITY_ID),
                (CONF_PRESENCE_ENTITY_IDS,),
            )

        options = self._options()
        schema: dict[Marker, Any] = {
            self._optional(CONF_PRESENCE_ENTITY_IDS, options): _entity(
                ["person", "device_tracker", "zone", "group", "binary_sensor", "input_boolean"],
                multiple=True,
            ),
            self._optional(CONF_PROXIMITY_ENTITY_ID, options): _entity("sensor"),
            vol.Required(CONF_RETURN_DISTANCE, default=options[CONF_RETURN_DISTANCE]): _number(
                0, 200, 1, "km"
            ),
            self._optional(CONF_OUTSIDE_HUMIDITY_ENTITY_ID, options): _entity(
                "sensor", device_class="humidity"
            ),
        }
        return self.async_show_form(step_id="presence", data_schema=vol.Schema(schema))
