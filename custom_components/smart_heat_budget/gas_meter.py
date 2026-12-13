"""Correct the burner power from a real gas meter.

The heat the budget counts comes from the burner power the boiler reports (or the gas use
settings). A real gas meter shows whether that is right: over the last week the gas the meter
counted against the gas estimated from the burner gives a factor, which scales the burner power
the budget plans and learns with. Days without heating, with a meter reset or with too little gas
are left out; the factor needs three days and stays within 0.7-1.3.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

DAYS_KEPT = 14
DAYS_USED = 7
MINIMUM_DAYS = 3
# Too little gas in a day to compare (summer, a day away)
MINIMUM_DAY_M3 = 0.5
LOWEST_FACTOR = 0.7
HIGHEST_FACTOR = 1.3


@dataclass
class GasMeterCalibration:
    day: str | None = None
    meter_start: float | None = None
    estimate_start: float | None = None
    meter_last: float | None = None
    estimate_last: float | None = None
    days: deque[tuple[str, float, float]] = field(default_factory=lambda: deque(maxlen=DAYS_KEPT))

    def update(self, day: str, *, meter_m3: float | None, estimate_m3: float) -> None:
        """Follow the meter and the estimate; close the day when the date changes."""
        if self.day is not None and day != self.day:
            self._close_day()
            self.meter_start = self.meter_last
            self.estimate_start = self.estimate_last
        self.day = day
        if meter_m3 is not None:
            if self.meter_start is None or (
                self.meter_last is not None and meter_m3 < self.meter_last
            ):
                # A new or replaced meter starts a fresh day
                self.meter_start = meter_m3
                self.estimate_start = estimate_m3
            self.meter_last = meter_m3
        if self.estimate_start is None:
            self.estimate_start = estimate_m3
        self.estimate_last = estimate_m3

    def _close_day(self) -> None:
        if (
            self.day is None
            or self.meter_start is None
            or self.meter_last is None
            or self.estimate_start is None
            or self.estimate_last is None
        ):
            return
        real = self.meter_last - self.meter_start
        estimate = self.estimate_last - self.estimate_start
        if real >= MINIMUM_DAY_M3 and estimate >= MINIMUM_DAY_M3:
            self.days.append((self.day, round(real, 3), round(estimate, 3)))

    @property
    def factor(self) -> float | None:
        """Return the meter's gas over the estimate of the last week, once there are 3 days."""
        recent = list(self.days)[-DAYS_USED:]
        if len(recent) < MINIMUM_DAYS:
            return None
        real = sum(day[1] for day in recent)
        estimate = sum(day[2] for day in recent)
        if estimate <= 0:
            return None
        return round(min(max(real / estimate, LOWEST_FACTOR), HIGHEST_FACTOR), 3)

    @property
    def attributes(self) -> dict[str, Any]:
        recent = list(self.days)[-DAYS_USED:]
        return {
            "gas_meter_factor": self.factor,
            "gas_meter_days": len(recent),
            "gas_meter_last_day": None
            if not recent
            else {"day": recent[-1][0], "meter_m3": recent[-1][1], "estimate_m3": recent[-1][2]},
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "day": self.day,
            "meter_start": self.meter_start,
            "estimate_start": self.estimate_start,
            "meter_last": self.meter_last,
            "estimate_last": self.estimate_last,
            "days": [list(day) for day in self.days],
        }

    def restore(self, data: object) -> None:
        if not isinstance(data, dict):
            return
        try:
            self.day = str(data["day"]) if data.get("day") else None
            for key in ("meter_start", "estimate_start", "meter_last", "estimate_last"):
                value = data.get(key)
                setattr(self, key, None if value is None else float(value))
            self.days.clear()
            for day in data.get("days") or []:
                self.days.append((str(day[0]), float(day[1]), float(day[2])))
        except TypeError, ValueError, IndexError, KeyError:
            return


# Manual readings: far enough apart to compare, and recent enough to describe the boiler now
MINIMUM_READING_DAYS = 3.0
MINIMUM_READING_M3 = 5.0
READINGS_WINDOW_DAYS = 60.0
READINGS_KEPT = 20
SECONDS_PER_DAY = 86400.0


@dataclass
class ManualGasReadings:
    """Gas meter readings typed in by hand, each with the estimated gas total at that moment.

    The meter's gas between the oldest reading of the last 60 days and the newest, against the
    gas estimated from the burner over the same time, gives the factor; the two must be at least
    3 days and 5 m³ apart.
    """

    readings: deque[tuple[float, float, float]] = field(
        default_factory=lambda: deque(maxlen=READINGS_KEPT)
    )

    def add(self, when: float, *, meter_m3: float, estimate_m3: float) -> None:
        """Record a reading taken now (a wall clock timestamp)."""
        if self.readings and meter_m3 < self.readings[-1][1]:
            # A new or replaced meter: the old readings no longer compare
            self.readings.clear()
        self.readings.append((when, meter_m3, estimate_m3))

    @property
    def last_reading(self) -> float | None:
        return self.readings[-1][1] if self.readings else None

    def _pair(self) -> tuple[tuple[float, float, float], tuple[float, float, float]] | None:
        if len(self.readings) < 2:  # noqa: PLR2004
            return None
        newest = self.readings[-1]
        for oldest in self.readings:
            days = (newest[0] - oldest[0]) / SECONDS_PER_DAY
            if days > READINGS_WINDOW_DAYS:
                continue
            if days < MINIMUM_READING_DAYS or newest[1] - oldest[1] < MINIMUM_READING_M3:
                return None
            return oldest, newest
        return None

    @property
    def factor(self) -> float | None:
        if (pair := self._pair()) is None:
            return None
        oldest, newest = pair
        estimate = newest[2] - oldest[2]
        if estimate <= 0:
            return None
        real = newest[1] - oldest[1]
        return round(min(max(real / estimate, LOWEST_FACTOR), HIGHEST_FACTOR), 3)

    @property
    def attributes(self) -> dict[str, Any]:
        pair = self._pair()
        return {
            "gas_meter_factor": self.factor,
            "gas_meter_readings": len(self.readings),
            "gas_meter_compared_days": None
            if pair is None
            else round((pair[1][0] - pair[0][0]) / SECONDS_PER_DAY, 1),
        }

    def to_list(self) -> list[list[float]]:
        return [list(reading) for reading in self.readings]

    def restore(self, data: object) -> None:
        if not isinstance(data, list):
            return
        try:
            readings = [(float(r[0]), float(r[1]), float(r[2])) for r in data]
        except TypeError, ValueError, IndexError:
            return
        self.readings.clear()
        self.readings.extend(readings)
