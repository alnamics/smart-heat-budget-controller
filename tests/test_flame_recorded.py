"""The flame tracker on burns recorded from a real boiler.

``data/recorded_block_burns.json`` holds 49 heating burns of a De Dietrich Lumea MPX read through
an OpenTherm Gateway every few seconds: seconds since the ignition with the control setpoint and
the flow temperature at each change. All ended with the setpoint at 45 °C, so the boiler ended
them. How each ended is read from the water:

- ``flame_lost``: the flame went out with the water well below the setpoint, mostly after the
  ignition spike when the boiler had gone down to its minimum power;
- ``cut_out``: the water was at the setpoint or above it moments before;
- ``hot_start``: lit on an exchanger still hot from hot water;
- ``unclear``: can be read either way, so nothing is asked of them.
"""

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from custom_components.smart_heat_budget.boiler import BoilerState
from custom_components.smart_heat_budget.const import BlockStatus, BoilerStatus
from custom_components.smart_heat_budget.flame import BlockState, Flame
from custom_components.smart_heat_budget.flow_guard import CUT_OUT_SECONDS, FlowGuard

BURNS: list[dict[str, Any]] = json.loads(
    (Path(__file__).parent / "data" / "recorded_block_burns.json").read_text()
)
BLOCK_ON = BlockState(status=BlockStatus.ON, on_seconds=7200)
UPDATE_SECONDS = 5
LOOPS = frozenset({"climate.room"})


class Player:
    """Plays recorded burns to a flame tracker on a clock of its own."""

    def __init__(self) -> None:
        self.flame = Flame()
        self.guard = FlowGuard()
        self.now = 1000.0

    def update(
        self, *, flame: bool, setpoint: float | None, flow: float | None, hot_water: bool = False
    ) -> None:
        with patch("custom_components.smart_heat_budget.flame.monotonic", lambda: self.now):
            self.flame.update(
                BoilerState(
                    is_active=True,
                    is_inactive=False,
                    status=BoilerStatus.HOT_WATER if hot_water else BoilerStatus.HEATING_UP,
                    flame_active=flame,
                    hot_water_active=hot_water,
                    setpoint=setpoint,
                    flow_temperature=flow,
                    return_temperature=25.0,
                    relative_modulation_level=0.0,
                ),
                BLOCK_ON,
            )
            # In the climate's order: the flame is judged before the guard learns
            self.guard.update(
                self.now,
                flame=flame,
                hot_water=hot_water,
                on_phase=True,
                loops=LOOPS,
                flow=flow,
                return_temperature=25.0,
                setpoint=setpoint,
                flame_lost=self.flame.last_burn_lost,
            )

    def play(
        self,
        burn: dict[str, Any],
        *,
        read_every: float | None = None,
        setpoint_shift: float = 0.0,
        with_flow: bool = True,
    ) -> None:
        """Play a burn; `read_every` lets the gateway read the flow only that often."""

        def value(series: list[list[float]], second: float) -> float:
            return next(reading for at, reading in reversed(series) if at <= second)

        def step(second: float, *, flame: bool) -> None:
            self.now = started + second
            read_at = second if read_every is None else second // read_every * read_every
            self.update(
                flame=flame,
                setpoint=value(burn["setpoint"], second) + setpoint_shift,
                flow=value(burn["flow"], read_at) if with_flow else None,
            )

        started = self.now
        ended = burn["duration"]
        seconds = {at for name in ("setpoint", "flow") for at, _ in burn[name]}
        seconds |= {float(at) for at in range(0, int(ended) + 1, UPDATE_SECONDS)}

        step(0.0, flame=False)
        for second in sorted(second for second in seconds if second < ended):
            step(second, flame=True)
        step(ended, flame=False)

    @property
    def ending(self) -> str:
        with patch("custom_components.smart_heat_budget.flame.monotonic", lambda: self.now):
            if self.flame.flame_loss_ends:
                assert not self.flame.cut_short_burn_ends
                return "flame_lost"
            return "cut_out" if self.flame.cut_short_burn_ends else "none"


def burns(ending: str) -> list[Any]:
    return [
        pytest.param(burn, id=f"burn-{burn['burn']}") for burn in BURNS if burn["ending"] == ending
    ]


@pytest.mark.parametrize("burn", burns("flame_lost"))
def test_a_lost_flame_is_told_from_the_water_it_ended_with(burn: dict[str, Any]) -> None:
    player = Player()
    player.play(burn)
    assert player.ending == "flame_lost"


@pytest.mark.parametrize("burn", burns("cut_out"))
def test_a_burn_the_boiler_cut_out_is_cut_short(burn: dict[str, Any]) -> None:
    player = Player()
    player.play(burn)
    assert player.ending == "cut_out"


@pytest.mark.parametrize("burn", burns("hot_start"))
def test_a_burn_on_a_hot_exchanger_is_neither(burn: dict[str, Any]) -> None:
    player = Player()
    player.play(burn)
    assert player.ending == "none"


@pytest.mark.parametrize("read_every", [10, 30, 60])
@pytest.mark.parametrize("burn", burns("cut_out"))
def test_a_cut_out_read_slowly_is_not_a_lost_flame(burn: dict[str, Any], read_every: int) -> None:
    player = Player()
    player.play(burn, read_every=read_every)
    assert player.ending != "flame_lost"


@pytest.mark.parametrize("burn", burns("flame_lost") + burns("cut_out"))
def test_without_a_flow_reading_every_such_burn_is_cut_short(burn: dict[str, Any]) -> None:
    player = Player()
    player.play(burn, with_flow=False)
    assert player.ending == "cut_out"


def recorded(number: int) -> dict[str, Any]:
    return next(burn for burn in BURNS if burn["burn"] == number)


def test_the_boilers_own_limit_counts_when_the_setpoint_is_above_it() -> None:
    """A boiler limited to 45 °C stops there although 55 °C is asked: a cut-out."""
    # Burn 14 ran 46 minutes and stopped at 43.4 °C
    player = Player()
    player.play(recorded(14), setpoint_shift=10.0)
    assert player.ending == "flame_lost"

    player = Player()
    player.flame.set_boiler_setpoint_limit(45.0)
    player.play(recorded(14), setpoint_shift=10.0)
    assert player.ending == "cut_out"

    # A limit that makes no sense is left out
    player = Player()
    player.flame.set_boiler_setpoint_limit(0.0)
    player.play(recorded(44))
    assert player.ending == "flame_lost"


def test_hot_water_excuses_only_the_last_lost_flame() -> None:
    """The boiler stopped the last burn for the cylinder; the flames lost before it stay."""
    player = Player()
    for number in (44, 45):
        player.play(recorded(number))
        player.now += 20
    assert len(player.flame.flame_loss_ends) == 2

    # Hot water is heated over many updates
    for _ in range(10):
        player.now += UPDATE_SECONDS
        player.update(flame=False, setpoint=45.0, flow=40.0, hot_water=True)
    assert len(player.flame.flame_loss_ends) == 1


@pytest.mark.parametrize("burn", burns("flame_lost"))
def test_a_lost_flame_does_not_teach_the_flow_guard(burn: dict[str, Any]) -> None:
    player = Player()
    for _ in range(3):
        player.play(burn)
        player.now += 600

    # A long burn took the heat before its flame was lost; a short one says nothing
    assert not player.guard.water_limited
    assert not player.guard.wait(player.now, flame=False, loops=LOOPS, water=40.0, setpoint=45.0)


@pytest.mark.parametrize("burn", burns("cut_out"))
def test_a_cut_out_still_teaches_the_flow_guard(burn: dict[str, Any]) -> None:
    player = Player()
    for _ in range(3):
        player.play(burn)
        player.now += 600

    assert player.guard.too_little_flow(LOOPS) is (burn["duration"] < CUT_OUT_SECONDS)
