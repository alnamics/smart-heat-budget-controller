"""Tests for the one control path: blocks at minimum power, modulation when overloaded."""

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import PropertyMock, patch

import pytest
from homeassistant.components.climate import HVACAction, HVACMode
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_heat_budget.climate import HeatBudgetClimate
from custom_components.smart_heat_budget.const import (
    CONF_ELECTRIC_POWER_ENTITY_ID,
    CONF_FLOOR_AREA,
    CONF_HEAT_LOSS_COEFFICIENT,
    CONF_INITIAL_HEAT_LOSS,
    CONF_KEEP_HEATING_BETWEEN_BLOCKS,
    CONF_LEARN_ONLY,
    CONF_MAXIMUM_SETPOINT,
    CONF_MINIMUM_SETPOINT,
    CONF_OUTSIDE_POWER_ENTITY_IDS,
    CONF_OUTSIDE_POWER_THRESHOLD,
    CONF_ROOMS,
    DOMAIN,
    MINIMUM_SETPOINT,
    BlockStatus,
)
from custom_components.smart_heat_budget.fake import FakeCoordinator
from custom_components.smart_heat_budget.flame import Flame
from custom_components.smart_heat_budget.heat_budget import HeatBudget
from tests.const import DEFAULT_USER_DATA

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def setup_climate(
    hass: HomeAssistant,
    options: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
) -> tuple[MockConfigEntry, HeatBudgetClimate, FakeCoordinator]:
    hass.states.async_set("sensor.test_inside_sensor", "20.0")
    hass.states.async_set("sensor.test_outside_sensor", "-5.0")

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={**DEFAULT_USER_DATA, CONF_MINIMUM_SETPOINT: 33, **(data or {})},
        options={CONF_MAXIMUM_SETPOINT: 45, **(options or {})},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    climate = entry.runtime_data.climate
    coordinator = entry.runtime_data.coordinator
    assert isinstance(climate, HeatBudgetClimate)
    assert isinstance(coordinator, FakeCoordinator)
    await climate.async_set_target_temperature(21.0)
    await climate.async_set_hvac_mode(HVACMode.HEAT)
    return entry, climate, coordinator


async def test_the_budget_starts_from_the_default_heat_loss(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass)

    # Not learned yet, but the blocks are dosed with the default from the first step
    assert not climate.heat_budget.ready
    assert climate.heat_budget.heat_loss == pytest.approx(0.12)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_fixed_heat_loss_is_ready_at_once(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass, {CONF_HEAT_LOSS_COEFFICIENT: 85})

    assert climate.heat_budget.ready
    assert climate.heat_budget.heat_loss == pytest.approx(0.085)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_block_burns_at_the_calibrated_setpoint(hass: HomeAssistant) -> None:
    entry, climate, coordinator = await setup_climate(hass)

    with patch.object(HeatBudget, "status", new_callable=PropertyMock, return_value=BlockStatus.ON):
        await climate.async_control_heating_loop()

    assert climate.setpoint == 33
    assert coordinator.setpoint == 33
    assert climate.relative_modulation_value == 0
    assert climate.hvac_action == HVACAction.HEATING
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_pause_sends_the_off_setpoint(hass: HomeAssistant) -> None:
    entry, climate, coordinator = await setup_climate(hass)

    with patch.object(
        HeatBudget, "status", new_callable=PropertyMock, return_value=BlockStatus.OFF
    ):
        await climate.async_control_heating_loop()

    assert climate.setpoint == MINIMUM_SETPOINT
    assert coordinator.setpoint == MINIMUM_SETPOINT
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_an_overloaded_budget_modulates_at_the_maximum_setpoint(
    hass: HomeAssistant,
) -> None:
    entry, climate, coordinator = await setup_climate(hass)

    with (
        patch.object(HeatBudget, "overloaded", new_callable=PropertyMock, return_value=True),
        patch.object(HeatBudget, "need", new_callable=PropertyMock, return_value=12.0),
        patch.object(
            FakeCoordinator, "boiler_capacity", new_callable=PropertyMock, return_value=24.0
        ),
        patch.object(
            FakeCoordinator, "minimum_boiler_capacity", new_callable=PropertyMock, return_value=6.0
        ),
    ):
        await climate.async_control_heating_loop()
        assert climate.setpoint == 45
        assert coordinator.setpoint == 45
        # (12 - 6) / (24 - 6) = 34 %, plus the margin
        assert climate.relative_modulation_value == 44

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_closed_room_valves_hold_the_block_back(hass: HomeAssistant) -> None:
    hass.states.async_set("climate.bedroom", "heat", {"temperature": 18, "current_temperature": 21})
    entry, climate, _ = await setup_climate(hass, data={CONF_ROOMS: ["climate.bedroom"]})

    with patch.object(HeatBudget, "status", new_callable=PropertyMock, return_value=BlockStatus.ON):
        await climate.async_control_heating_loop()

    assert not climate.valves_open
    assert climate.setpoint == MINIMUM_SETPOINT
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_switching_off_hands_the_boiler_back(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass)

    await climate.async_set_hvac_mode(HVACMode.OFF)

    assert climate.hvac_action == HVACAction.OFF
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_the_floor_area_gives_the_free_heat(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass, {CONF_FLOOR_AREA: 87})

    assert climate.heat_budget.free_heat == pytest.approx(87 * 6 / 1000)
    assert climate.heat_budget.free_heat_source == "floor_area"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_the_house_electricity_leaves_out_the_loads_outside(hass: HomeAssistant) -> None:
    hass.states.async_set("sensor.house_power", "650", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.garden_pump", "0.2", {"unit_of_measurement": "kW"})
    entry, climate, _ = await setup_climate(
        hass,
        {
            CONF_ELECTRIC_POWER_ENTITY_ID: "sensor.house_power",
            CONF_OUTSIDE_POWER_ENTITY_IDS: ["sensor.garden_pump"],
            CONF_OUTSIDE_POWER_THRESHOLD: 7.0,
        },
    )

    assert climate._house_electricity() == pytest.approx(0.45)

    # A car charging on the drive without a sensor of its own
    hass.states.async_set("sensor.house_power", "9900", {"unit_of_measurement": "W"})
    assert climate._house_electricity() is None
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_the_rooms_mean_includes_the_room_sensor(hass: HomeAssistant) -> None:
    hass.states.async_set("climate.bedroom", "heat", {"current_temperature": 22.0})
    hass.states.async_set("climate.attic", "heat", {"current_temperature": 23.5})
    entry, climate, _ = await setup_climate(
        hass, data={CONF_ROOMS: ["climate.bedroom", "climate.attic"]}
    )

    assert climate._rooms_mean_temperature() == pytest.approx((20.0 + 22.0 + 23.5) / 3)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_starting_heat_loss_is_used_at_once(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass, {CONF_INITIAL_HEAT_LOSS: 85})

    assert climate.heat_budget.ready
    assert climate.heat_budget.heat_loss == pytest.approx(0.085)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_learning_only_plans_but_leaves_the_burns_to_the_boiler(
    hass: HomeAssistant,
) -> None:
    entry, climate, coordinator = await setup_climate(
        hass, {CONF_LEARN_ONLY: True, CONF_KEEP_HEATING_BETWEEN_BLOCKS: True}
    )

    with patch.object(
        HeatBudget, "status", new_callable=PropertyMock, return_value=BlockStatus.OFF
    ):
        await climate.async_control_heating_loop()

    assert climate.learn_only
    assert climate.extra_state_attributes is not None
    assert climate.extra_state_attributes["learn_only"] is True
    # The flame is not judged against the plan, and nothing is kept on between blocks
    assert climate._block_state() is None
    assert not climate.heating_kept_on
    assert coordinator.learn_only
    # The rooms are not switched around for a measurement the boiler would not burn for
    with pytest.raises(ServiceValidationError):
        await climate.async_measure_loops()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_cut_short_blocks_raise_the_block_setpoint(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass)
    started = climate.block_setpoint.started

    with (
        patch.object(HeatBudget, "status", new_callable=PropertyMock, return_value=BlockStatus.ON),
        patch.object(
            Flame,
            "cut_short_burn_ends",
            new_callable=PropertyMock,
            return_value=(started + 1, started + 2),
        ),
    ):
        await climate.async_control_heating_loop()

    assert climate.minimum_setpoint_value == 34
    # Kept for the next start without a reload
    assert entry.options[CONF_MINIMUM_SETPOINT] == 34
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_the_outside_temperature_is_held_through_an_outage(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass)
    assert climate.current_outside_temperature == -5.0

    hass.states.async_set("sensor.test_outside_sensor", "unavailable")
    assert climate.current_outside_temperature == -5.0
    assert climate._outside_source == "held"
    assert "inputs_missing" not in climate.control_problems

    later = dt_util.utcnow() + timedelta(hours=7)
    with patch("custom_components.smart_heat_budget.climate.dt_util.utcnow", return_value=later):
        assert climate.current_outside_temperature is None
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_the_plan_accuracy_sensor_follows_the_day(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass)

    await climate.async_control_heating_loop()
    await climate.async_control_heating_loop()

    state = hass.states.get("sensor.mock_title_plan_accuracy")
    assert state is not None
    assert climate.plan_accuracy.day is not None
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_gas_meter_reading_is_typed_in(hass: HomeAssistant) -> None:
    entry, climate, _ = await setup_climate(hass)

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.mock_title_gas_meter_reading", "value": 1234.567},
        blocking=True,
    )

    state = hass.states.get("number.mock_title_gas_meter_reading")
    assert state is not None
    assert float(state.state) == pytest.approx(1234.567)
    assert climate.gas_readings.last_reading == pytest.approx(1234.567)
    assert await hass.config_entries.async_unload(entry.entry_id)
