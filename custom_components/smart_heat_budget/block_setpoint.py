"""Keep the block setpoint just above the flow the boiler settles at on minimum power.

A block burns at minimum power, where the flow climbs to a plateau some kelvin above the return.
Below that plateau the boiler reaches the setpoint and cuts out: the block is cut short. Far
above it, a boiler that does not fully keep to the modulation limit pushes its power up. The
calibration finds the plateau once; the floor, the open loops and the season move it.

Each block burn teaches something. Burns the boiler cuts short, without hot water, a lost flame
or too little water to blame, raise the setpoint by a kelvin. Long burns show the plateau: when
the last several all stayed well below the setpoint and nothing was cut short for two days, it
comes down by half a kelvin, never closer than two kelvin above the highest plateau.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

SECONDS_PER_HOUR = 3600.0

RAISE_STEP_K = 1.0
LOWER_STEP_K = 0.5
# One cut-out can be a fluke (a loop closing at the wrong moment); two in a day are the setpoint
CUT_SHORTS_TO_RAISE = 2
CUT_SHORT_WINDOW_SECONDS = 24 * SECONDS_PER_HOUR
# A burn this long at the block setpoint has reached its plateau
SETTLED_BURN_SECONDS = 600.0
PLATEAU_SAMPLES = 8
MINIMUM_PLATEAUS = 6
# Lowered only while every recent plateau stayed this far below the setpoint, and never closer
# to the highest of them than the keep margin
LOWER_MARGIN_K = 3.0
KEEP_ABOVE_PLATEAU_K = 2.0
LOWER_HOLD_SECONDS = 24 * SECONDS_PER_HOUR
QUIET_AFTER_CUT_SHORT_SECONDS = 48 * SECONDS_PER_HOUR
# No boiler holds less than this on minimum power with a floor behind it
LOWEST_BLOCK_SETPOINT = 25.0
# Room left under the maximum flow temperature
HIGHEST_BELOW_MAXIMUM_K = 1.0


@dataclass
class BlockSetpointTuner:
    """Follow the block setpoint from how the block burns went."""

    value: float
    # Cut-outs already counted, by when they ended; earlier ones (from before a restart) are
    # not this setpoint's
    started: float
    _cut_shorts: deque[float] = field(default_factory=deque)
    _plateaus: deque[float] = field(default_factory=lambda: deque(maxlen=PLATEAU_SAMPLES))
    _seen_until: float | None = None
    _burn_started: float | None = None
    _burn_peak: float | None = None
    _last_change: float | None = None
    _last_cut_short: float | None = None

    def __post_init__(self) -> None:
        self._seen_until = self.started

    def update(
        self,
        now: float,
        *,
        burning: bool,
        flow: float | None,
        cut_short_ends: tuple[float, ...],
        water_limited: bool,
        maximum: float,
    ) -> float | None:
        """Take one control step; return the new setpoint when it changes."""
        self._follow_burn(now, burning=burning, flow=flow)

        new_ends = [end for end in cut_short_ends if end > (self._seen_until or 0.0)]
        if new_ends:
            self._seen_until = max(new_ends)
            if not water_limited:
                self._cut_shorts.extend(new_ends)
                self._last_cut_short = max(new_ends)
        while self._cut_shorts and now - self._cut_shorts[0] > CUT_SHORT_WINDOW_SECONDS:
            self._cut_shorts.popleft()

        highest = maximum - HIGHEST_BELOW_MAXIMUM_K
        if len(self._cut_shorts) >= CUT_SHORTS_TO_RAISE and self.value < highest:
            return self._change(now, min(self.value + RAISE_STEP_K, highest))

        if self._may_lower(now):
            plateau = max(self._plateaus)
            lowest = max(LOWEST_BLOCK_SETPOINT, plateau + KEEP_ABOVE_PLATEAU_K)
            if self.value - LOWER_STEP_K >= lowest:
                return self._change(now, self.value - LOWER_STEP_K)
        return None

    def _follow_burn(self, now: float, *, burning: bool, flow: float | None) -> None:
        if burning:
            if self._burn_started is None:
                self._burn_started = now
                self._burn_peak = None
            if flow is not None and (self._burn_peak is None or flow > self._burn_peak):
                self._burn_peak = flow
            return
        if (
            self._burn_started is not None
            and self._burn_peak is not None
            and now - self._burn_started >= SETTLED_BURN_SECONDS
        ):
            self._plateaus.append(self._burn_peak)
        self._burn_started = None
        self._burn_peak = None

    def _may_lower(self, now: float) -> bool:
        return (
            len(self._plateaus) >= MINIMUM_PLATEAUS
            and max(self._plateaus) + LOWER_MARGIN_K <= self.value
            and (self._last_change is None or now - self._last_change >= LOWER_HOLD_SECONDS)
            and (
                self._last_cut_short is None
                or now - self._last_cut_short >= QUIET_AFTER_CUT_SHORT_SECONDS
            )
            and now - self.started >= LOWER_HOLD_SECONDS
        )

    def _change(self, now: float, value: float) -> float:
        self.value = round(value, 1)
        self._last_change = now
        # What was seen at the old setpoint says nothing about the new one
        self._cut_shorts.clear()
        self._plateaus.clear()
        return self.value

    @property
    def plateau(self) -> float | None:
        """The highest flow of the recent long block burns."""
        return max(self._plateaus) if self._plateaus else None

    @property
    def attributes(self) -> dict[str, Any]:
        return {
            "block_setpoint_plateau": None if self.plateau is None else round(self.plateau, 1),
            "block_setpoint_cut_shorts_24h": len(self._cut_shorts),
        }
