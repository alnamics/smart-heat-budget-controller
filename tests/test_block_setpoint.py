"""Tests for following the block setpoint from the block burns."""

from itertools import pairwise

from custom_components.smart_heat_budget.block_setpoint import (
    LOWER_HOLD_SECONDS,
    SETTLED_BURN_SECONDS,
    BlockSetpointTuner,
)

HOUR = 3600.0


def step(
    tuner: BlockSetpointTuner,
    now: float,
    *,
    burning: bool = False,
    flow: float | None = None,
    ends: tuple[float, ...] = (),
    water_limited: bool = False,
) -> float | None:
    return tuner.update(
        now,
        burning=burning,
        flow=flow,
        cut_short_ends=ends,
        water_limited=water_limited,
        maximum=45.0,
    )


def burn(tuner: BlockSetpointTuner, start: float, peak: float, seconds: float = 1800) -> float:
    """Burn a block whose flow climbs to the peak; return when it ended."""
    now = start
    while now < start + seconds:
        step(tuner, now, burning=True, flow=peak - 2 + 2 * (now - start) / seconds)
        now += 30
    step(tuner, now)
    return now


def test_two_cut_short_blocks_in_a_day_raise_it_by_a_kelvin() -> None:
    tuner = BlockSetpointTuner(33.0, started=0.0)

    assert step(tuner, HOUR, ends=(HOUR - 60,)) is None
    assert step(tuner, 3 * HOUR, ends=(HOUR - 60, 3 * HOUR - 60)) == 34.0
    assert tuner.value == 34.0
    # The cut-outs seen before are not counted again at the new setpoint
    assert step(tuner, 4 * HOUR, ends=(HOUR - 60, 3 * HOUR - 60)) is None


def test_cut_outs_a_day_apart_do_not_raise_it() -> None:
    tuner = BlockSetpointTuner(33.0, started=0.0)

    step(tuner, HOUR, ends=(HOUR - 60,))
    assert step(tuner, 30 * HOUR, ends=(HOUR - 60, 30 * HOUR - 60)) is None


def test_too_little_water_or_an_earlier_start_is_not_the_setpoint() -> None:
    tuner = BlockSetpointTuner(33.0, started=10 * HOUR)

    # Cut-outs from before the start belong to another setpoint
    assert step(tuner, 11 * HOUR, ends=(2 * HOUR, 3 * HOUR)) is None
    # With too few loops open the water is to blame
    ends = (2 * HOUR, 3 * HOUR, 11 * HOUR, 11.5 * HOUR)
    assert step(tuner, 12 * HOUR, ends=ends, water_limited=True) is None


def test_it_never_goes_above_the_maximum() -> None:
    tuner = BlockSetpointTuner(43.5, started=0.0)

    assert step(tuner, HOUR, ends=(HOUR - 120, HOUR - 60)) == 44.0


def test_long_burns_well_below_it_lower_it_slowly() -> None:
    tuner = BlockSetpointTuner(40.0, started=0.0)
    now = LOWER_HOLD_SECONDS
    changes: list[tuple[float, float]] = []
    for _ in range(200):
        before = tuner.value
        now = burn(tuner, now, peak=33.0) + HOUR
        if tuner.value != before:
            changes.append((now, tuner.value))

    assert changes[0][1] == 39.5
    # Half a kelvin a day at most, and never closer than 2 K above the plateau
    assert all(b - a >= LOWER_HOLD_SECONDS - 2 * HOUR for (a, _), (b, _) in pairwise(changes))
    assert 35.0 <= tuner.value <= 36.0


def test_short_burns_show_no_plateau() -> None:
    tuner = BlockSetpointTuner(40.0, started=0.0)
    now = LOWER_HOLD_SECONDS
    for _ in range(10):
        now = burn(tuner, now, peak=30.0, seconds=SETTLED_BURN_SECONDS - 60) + HOUR

    assert tuner.plateau is None
    assert tuner.value == 40.0


def test_a_recent_cut_out_holds_it_up() -> None:
    tuner = BlockSetpointTuner(40.0, started=0.0)
    now = LOWER_HOLD_SECONDS
    step(tuner, now, ends=(now - 60,))
    for _ in range(8):
        now = burn(tuner, now, peak=33.0) + HOUR

    # Six hours after a cut-out, with plateaus well below: still held
    assert tuner.value == 40.0
