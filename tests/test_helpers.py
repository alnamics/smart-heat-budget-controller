import pytest

from custom_components.smart_heat_budget.helpers import (
    convert_time_str_to_seconds,
    float_value,
    snake_case,
)


def test_convert_time_str_to_seconds() -> None:
    assert convert_time_str_to_seconds("01:02:03") == 3723


def test_convert_time_str_to_seconds_rejects_invalid_input() -> None:
    with pytest.raises(ValueError, match="Invalid time format"):
        convert_time_str_to_seconds("not a time")


def test_float_value_takes_only_finite_numbers() -> None:
    assert float_value("21.5") == pytest.approx(21.5)
    assert float_value("nan") is None
    assert float_value("on") is None
    assert float_value(None) is None


def test_snake_case() -> None:
    assert snake_case("HeatBudget-Mode") == "heat_budget_mode"
