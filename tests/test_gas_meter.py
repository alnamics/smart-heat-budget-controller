"""Tests for correcting the burner power from a real gas meter."""

import pytest

from custom_components.smart_heat_budget.gas_meter import GasMeterCalibration, ManualGasReadings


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


DAY = 86400.0


def test_two_readings_days_apart_give_the_factor() -> None:
    readings = ManualGasReadings()
    readings.add(0, meter_m3=1000.0, estimate_m3=50.0)
    readings.add(DAY, meter_m3=1003.0, estimate_m3=52.5)
    # One day and 3 m³ apart: too close to compare
    assert readings.factor is None

    readings.add(5 * DAY, meter_m3=1022.0, estimate_m3=70.0)
    assert readings.factor == pytest.approx(22.0 / 20.0)
    assert readings.attributes["gas_meter_compared_days"] == 5.0


def test_old_readings_and_a_new_meter_are_left_out() -> None:
    readings = ManualGasReadings()
    readings.add(0, meter_m3=1000.0, estimate_m3=50.0)
    readings.add(70 * DAY, meter_m3=1100.0, estimate_m3=140.0)
    # The only other reading is older than 60 days
    assert readings.factor is None

    readings.add(75 * DAY, meter_m3=3.0, estimate_m3=150.0)
    assert list(readings.readings) == [(75 * DAY, 3.0, 150.0)]


def test_manual_readings_survive_a_restart() -> None:
    readings = ManualGasReadings()
    readings.add(0, meter_m3=1000.0, estimate_m3=50.0)
    readings.add(5 * DAY, meter_m3=1022.0, estimate_m3=70.0)

    restored = ManualGasReadings()
    restored.restore(readings.to_list())

    assert restored.factor == readings.factor
