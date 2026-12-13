"""Tests for the daily plan accuracy."""

import pytest

from custom_components.smart_heat_budget.plan_accuracy import PlanAccuracy


def run_day(accuracy: PlanAccuracy, day: str, start: float, *, error: float) -> float:
    now = start
    for _ in range(2880):
        accuracy.update(now, day, counting=True, need_kw=2.0, heat_kw=2.2, error_k=error)
        now += 30
    return now


def test_a_day_is_closed_at_midnight() -> None:
    accuracy = PlanAccuracy()
    now = run_day(accuracy, "2026-12-13", 0.0, error=-0.2)
    accuracy.update(now, "2026-12-14", counting=True, need_kw=0, heat_kw=0, error_k=0)

    yesterday = accuracy.yesterday
    assert yesterday is not None
    assert yesterday["day"] == "2026-12-13"
    assert yesterday["planned_kwh"] == pytest.approx(48.0, abs=0.1)
    assert yesterday["delivered_share"] == pytest.approx(1.1)
    assert yesterday["mean_error_k"] == pytest.approx(-0.2)
    assert yesterday["mean_absolute_error_k"] == pytest.approx(0.2)
    today = accuracy.summary()
    assert today is not None
    assert today["planned_kwh"] == 0


def test_gaps_and_pauses_are_not_counted() -> None:
    accuracy = PlanAccuracy()
    accuracy.update(0, "d", counting=True, need_kw=1, heat_kw=1, error_k=0.1)
    # A restart: an hour without steps counts two minutes at most
    accuracy.update(3600, "d", counting=True, need_kw=1, heat_kw=1, error_k=0.1)
    accuracy.update(3630, "d", counting=False, need_kw=1, heat_kw=1, error_k=0.1)

    summary = accuracy.summary()
    assert summary is not None
    assert summary["hours"] == pytest.approx(120 / 3600, abs=0.1)


def test_the_day_so_far_survives_a_restart() -> None:
    accuracy = PlanAccuracy()
    run_day(accuracy, "2026-12-13", 0.0, error=0.1)

    restored = PlanAccuracy()
    restored.restore(accuracy.to_dict())

    assert restored.summary() == accuracy.summary()
    restored.restore("nonsense")
    assert restored.summary() == accuracy.summary()
