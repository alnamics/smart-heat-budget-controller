"""Small helpers shared by the modules."""

import math
from re import sub
from time import monotonic
from typing import TYPE_CHECKING

from homeassistant.util import dt

if TYPE_CHECKING:
    from homeassistant.core import State


def seconds_since(start_time: float | None) -> float:
    """Calculate the elapsed seconds since a given start time, or zero if it is not valid."""
    if start_time is None:
        return 0.0

    return monotonic() - start_time


def state_age_seconds(state: State) -> float:
    """Return the age of a HA state in seconds."""
    return (dt.utcnow() - state.last_reported).total_seconds()


def is_state_stale(state: State | None, max_age_seconds: float) -> bool:
    """Return True when the state is older than max_age_seconds."""
    if state is None or max_age_seconds <= 0:
        return False

    return state_age_seconds(state) > max_age_seconds


def convert_time_str_to_seconds(time_str: str) -> int:
    """Convert a time string in the format 'HH:MM:SS' to seconds."""
    if (date_time := dt.parse_time(time_str)) is None:
        msg = f"Invalid time format. Expected 'HH:MM:SS', got '{time_str}'"
        raise ValueError(msg)

    return round((date_time.hour * 3600) + (date_time.minute * 60) + date_time.second, 0)


def snake_case(value: str) -> str:
    """Transform a string from CamelCase or kebab-case to snake_case."""
    return "_".join(
        sub("([A-Z][a-z]+)", r" \1", sub("([A-Z]+)", r" \1", value.replace("-", " "))).split()
    ).lower()


def float_value(value: float | str | None) -> float | None:
    """Safely convert a value to a finite float, returning None if the conversion fails."""
    if value is None:
        return None

    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except TypeError, ValueError:
        return None


def int_value(value: float | str | None) -> int | None:
    """Safely convert a value to an int, returning None if the conversion fails."""
    result = float_value(value)
    return int(result) if result is not None else None
