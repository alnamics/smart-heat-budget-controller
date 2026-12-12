"""Tests for the setup and settings screens."""

from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import SOURCE_USER
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_heat_budget.const import (
    CONF_DEVICE,
    CONF_LEARN_ONLY,
    CONF_MAXIMUM_SETPOINT,
    CONF_MINIMUM_SETPOINT,
    CONF_MODE,
    CONF_ROOMS,
    DOMAIN,
    MODE_SERIAL,
    MODE_SWITCH,
)
from tests.const import DEFAULT_USER_DATA

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigFlowResult
    from homeassistant.core import HomeAssistant


async def test_the_menu_does_not_offer_sat(hass: HomeAssistant) -> None:
    MockConfigEntry(domain="sat", data={CONF_MODE: MODE_SERIAL}).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    assert "sat" not in result["menu_options"]
    assert "serial" in result["menu_options"]


async def test_a_switch_is_set_up_without_calibration(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "switch"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Boiler", CONF_DEVICE: "switch.boiler", CONF_MINIMUM_SETPOINT: 50},
    )
    assert result["step_id"] == "sensors"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "inside_sensor_entity_id": "sensor.inside",
            "outside_sensor_entity_id": ["sensor.outside"],
        },
    )
    assert result["step_id"] == "house"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "floor_area": 87,
            "initial_heat_loss_coefficient": 85,
            "initial_heat_capacity": 0,
            CONF_LEARN_ONLY: True,
        },
    )
    assert result["step_id"] == "rooms"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ROOMS: ["climate.bedroom"]}
    )

    assert result["type"] == "create_entry"
    assert result["data"][CONF_MODE] == MODE_SWITCH
    assert result["data"][CONF_ROOMS] == ["climate.bedroom"]
    assert result["data"]["thermostat"] is None
    assert result["options"][CONF_LEARN_ONLY] is True
    assert result["options"]["initial_heat_loss_coefficient"] == 85
    assert result["options"]["floor_area"] == 87
    assert CONF_LEARN_ONLY not in result["data"]


async def reconfigure_to_manual_setpoint(
    hass: HomeAssistant, entry: MockConfigEntry, choice: str = "overshoot_protection"
) -> ConfigFlowResult:
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "sensors"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "inside_sensor_entity_id": "sensor.test_inside_sensor",
            "outside_sensor_entity_id": ["sensor.test_outside_sensor"],
        },
    )
    assert result["step_id"] == "house"
    # The house step offers what the entry has, and the floor area is kept
    schema = result["data_schema"]
    assert schema is not None
    field = next(key for key in schema.schema if key == "floor_area")
    assert field.default() == entry.options.get("floor_area", 0)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "floor_area": entry.options.get("floor_area", 0),
            "initial_heat_loss_coefficient": 0,
            "initial_heat_capacity": 0,
            CONF_LEARN_ONLY: False,
        },
    )
    assert result["step_id"] == "rooms"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "calibrate_system"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": choice}
    )


async def test_reconfigure_takes_a_block_setpoint_by_hand(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data={**DEFAULT_USER_DATA, CONF_DEVICE: "fake"}, options={"floor_area": 87}
    )
    entry.add_to_hass(hass)

    result = await reconfigure_to_manual_setpoint(hass, entry)
    assert result["step_id"] == "overshoot_protection"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_MINIMUM_SETPOINT: 33.5}
    )
    assert result["step_id"] == "manufacturer"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"manufacturer": "DeDietrich"}
    )
    await hass.async_block_till_done()

    assert result["type"] == "abort"
    assert result["reason"] == "reconfigure_successful"
    assert entry.options[CONF_MINIMUM_SETPOINT] == 33.5
    assert entry.options["floor_area"] == 87
    assert entry.data["manufacturer"] == "DeDietrich"


async def test_the_block_setpoint_can_start_at_the_maximum(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={**DEFAULT_USER_DATA, CONF_DEVICE: "fake"},
        options={CONF_MAXIMUM_SETPOINT: 45},
    )
    entry.add_to_hass(hass)

    result = await reconfigure_to_manual_setpoint(hass, entry, "maximum_setpoint")
    assert result["step_id"] == "manufacturer"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"manufacturer": "DeDietrich"}
    )
    await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    assert entry.options[CONF_MINIMUM_SETPOINT] == 45


async def test_a_block_setpoint_above_the_maximum_is_refused(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={**DEFAULT_USER_DATA, CONF_DEVICE: "fake"},
        options={CONF_MAXIMUM_SETPOINT: 45},
    )
    entry.add_to_hass(hass)

    result = await reconfigure_to_manual_setpoint(hass, entry)
    assert result["step_id"] == "overshoot_protection"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_MINIMUM_SETPOINT: 50}
    )

    assert result["errors"] == {CONF_MINIMUM_SETPOINT: "maximum_setpoint_below_minimum_setpoint"}


async def configure_options(
    hass: HomeAssistant, entry: MockConfigEntry, step: str, user_input: dict[str, Any]
) -> ConfigFlowResult:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )
    assert result["step_id"] == step
    result = await hass.config_entries.options.async_configure(result["flow_id"], user_input)
    await hass.async_block_till_done()
    return result


async def setup_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data={**DEFAULT_USER_DATA, CONF_MINIMUM_SETPOINT: 33})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_the_options_menu_has_every_group(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["menu_options"] == [
        "general",
        "presets",
        "heat_budget",
        "rooms_and_windows",
        "hot_water",
        "presence",
        "boiler",
    ]


async def test_the_heat_budget_settings_are_saved(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)

    result = await configure_options(
        hass,
        entry,
        "heat_budget",
        {
            "floor_area": 87,
            "initial_heat_loss_coefficient": 85,
            "initial_heat_capacity": 11,
            "electric_power_entity_id": "sensor.house_power",
            "outside_power_threshold": 7,
            "heat_budget_forecast_hours": 6,
            "setback_temperature": 0,
            "warm_weather_shutdown_temperature": 16,
            "advanced": {
                "heat_loss_coefficient": 0,
                "heat_capacity": 0,
                "heat_budget_period": "60",
                "heat_budget_minimum_burn": "00:10:00",
            },
        },
    )

    assert result["type"] == "create_entry"
    assert entry.options["floor_area"] == 87
    assert entry.options["electric_power_entity_id"] == "sensor.house_power"
    # The advanced section is stored flat, and a cleared entity is removed
    assert entry.options["heat_budget_period"] == "60"
    assert entry.options["weather_forecast_entity_id"] is None
    assert entry.options["outside_power_entity_ids"] == []


async def test_the_maximum_below_the_block_setpoint_is_refused(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)

    result = await configure_options(
        hass,
        entry,
        "general",
        {
            CONF_LEARN_ONLY: False,
            CONF_MAXIMUM_SETPOINT: 30,
            CONF_MINIMUM_SETPOINT: 33,
            "default_hvac_mode": "heat",
            "frost_protection_temperature": 6,
            "sensor_max_value_age": "06:00:00",
            "advanced": {
                "target_temperature_step": 0.5,
                "calibration_flame_timeout": "00:10:00",
                "calibration_plateau_timeout": "00:40:00",
            },
        },
    )

    assert result["errors"] == {CONF_MAXIMUM_SETPOINT: "maximum_setpoint_below_minimum_setpoint"}


async def test_learn_only_is_switched_off_in_the_general_settings(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)

    result = await configure_options(
        hass,
        entry,
        "general",
        {
            CONF_LEARN_ONLY: True,
            CONF_MAXIMUM_SETPOINT: 45,
            CONF_MINIMUM_SETPOINT: 33,
            "default_hvac_mode": "heat",
            "frost_protection_temperature": 6,
            "sensor_max_value_age": "06:00:00",
            "advanced": {
                "target_temperature_step": 0.5,
                "calibration_flame_timeout": "00:10:00",
                "calibration_plateau_timeout": "00:40:00",
            },
        },
    )

    assert result["type"] == "create_entry"
    assert entry.options[CONF_LEARN_ONLY] is True
    assert entry.options[CONF_MINIMUM_SETPOINT] == 33
