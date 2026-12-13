"""Tests for correcting the burner power from a real gas meter."""

import pytest

from custom_components.smart_heat_budget.gas_meter import GasMeterCalibration


def days(calibration: GasMeterCalibration, count: int, *, real: float, estimate: float) -> None:
    meter, estimated = 1000.0, 50.0
    for day in range(count + 1):
        calibration.update(f"d{day:02d}", meter_m3=meter, estimate_m3=estimated)
        meter += real
        estimated += estimate
        calibration.update(f"d{day:02d}", meter_m3=meter, estimate_m3=estimated)


def test_three_days_give_the_factor() -> None:
    calibration = GasMeterCalibration()
    days(calibration, 2, real=5.5, estimate=5.0)
    assert calibration.factor is None

    days(calibration, 4, real=5.5, estimate=5.0)
    assert calibration.factor == pytest.approx(1.1)


def test_the_factor_is_kept_within_bounds() -> None:
    calibration = GasMeterCalibration()
    days(calibration, 5, real=10.0, estimate=5.0)

    assert calibration.factor == pytest.approx(1.3)


def test_days_with_little_gas_or_a_meter_reset_are_left_out() -> None:
    calibration = GasMeterCalibration()
    days(calibration, 5, real=0.2, estimate=0.2)
    assert calibration.factor is None

    calibration.update("x", meter_m3=5.0, estimate_m3=100.0)
    calibration.update("x", meter_m3=3.0, estimate_m3=101.0)
    calibration.update("y", meter_m3=3.0, estimate_m3=101.0)
    assert calibration.factor is None


def test_it_survives_a_restart() -> None:
    calibration = GasMeterCalibration()
    days(calibration, 4, real=5.5, estimate=5.0)

    restored = GasMeterCalibration()
    restored.restore(calibration.to_dict())

    assert restored.factor == calibration.factor
    assert restored.attributes == calibration.attributes
