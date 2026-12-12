"""The room thermostats whose valves open the floor loops."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.climate import HVACAction, HVACMode
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN

from .helpers import float_value

if TYPE_CHECKING:
    from homeassistant.core import State

# Better Thermostat names the sensor it controls with
SENSOR_TEMPERATURE_ID = "sensor_temperature_id"


def is_heating_blocked(state: State | None) -> bool:
    """Return True if the climate reports a reason its heating is blocked.

    Better Thermostat sets `heating_blocked_by`; some of its list attributes arrive as JSON strings.
    """
    if state is None:
        return False
    return state.attributes.get("heating_blocked_by") not in (None, "", "[]", [], ())


def wants_heat(state: State | None, valve_offset: float = 0.0) -> bool:
    """Return whether a room thermostat asks for heat, that is whether its valve is open.

    A thermostat that reports no action is taken as open while its room is below the target
    by the valve offset.
    """
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE, HVACMode.OFF):
        return False
    if is_heating_blocked(state):
        return False

    if (hvac_action := state.attributes.get("hvac_action")) is not None:
        return bool(hvac_action == HVACAction.HEATING)

    target = float_value(state.attributes.get("temperature"))
    current = float_value(state.attributes.get("current_temperature"))
    return current is not None and target is not None and target >= current + valve_offset
