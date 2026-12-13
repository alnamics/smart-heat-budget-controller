"""How well the heat budget held the house: the heat planned against the heat given, per day.

Each control step while heating adds the heat the budget asked for, the heat the burner gave
for space heating and how far the room was from its target. At midnight the day is closed:
the planned and given heat, the share given, and the mean, mean absolute and largest room
deviation. A budget that holds the room within a few tenths of a kelvin with the given heat
close to the planned one knows the house.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Longer gaps (a restart, an outage) are not counted as heating time
MAXIMUM_STEP_SECONDS = 120.0
SECONDS_PER_HOUR = 3600.0


@dataclass
class PlanAccuracy:
    day: str | None = None
    planned_kwh: float = 0.0
    delivered_kwh: float = 0.0
    error_kh: float = 0.0
    absolute_error_kh: float = 0.0
    largest_error_k: float = 0.0
    seconds: float = 0.0
    yesterday: dict[str, Any] | None = None
    _last: float | None = None

    def update(
        self,
        now: float,
        day: str,
        *,
        counting: bool,
        need_kw: float,
        heat_kw: float,
        error_k: float | None,
    ) -> None:
        """Add one control step; close the day when the date changes."""
        if self.day is not None and day != self.day:
            self._close_day()
        self.day = day

        last, self._last = self._last, now
        if not counting or error_k is None or last is None:
            return
        step = min(now - last, MAXIMUM_STEP_SECONDS)
        if step <= 0:
            return
        hours = step / SECONDS_PER_HOUR
        self.planned_kwh += max(need_kw, 0.0) * hours
        self.delivered_kwh += max(heat_kw, 0.0) * hours
        self.error_kh += error_k * hours
        self.absolute_error_kh += abs(error_k) * hours
        self.largest_error_k = max(self.largest_error_k, abs(error_k))
        self.seconds += step

    def _close_day(self) -> None:
        summary = self.summary()
        # A day with less than an hour of heating says nothing
        if summary is not None and summary["hours"] >= 1:
            self.yesterday = {"day": self.day, **summary}
        self.planned_kwh = self.delivered_kwh = 0.0
        self.error_kh = self.absolute_error_kh = self.largest_error_k = 0.0
        self.seconds = 0.0

    def summary(self) -> dict[str, Any] | None:
        """Return the day so far."""
        if self.seconds <= 0:
            return None
        hours = self.seconds / SECONDS_PER_HOUR
        return {
            "planned_kwh": round(self.planned_kwh, 1),
            "delivered_kwh": round(self.delivered_kwh, 1),
            "delivered_share": round(self.delivered_kwh / self.planned_kwh, 2)
            if self.planned_kwh > 0
            else None,
            "mean_error_k": round(self.error_kh / hours, 2),
            "mean_absolute_error_k": round(self.absolute_error_kh / hours, 2),
            "largest_error_k": round(self.largest_error_k, 2),
            "hours": round(hours, 1),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "day": self.day,
            "planned_kwh": self.planned_kwh,
            "delivered_kwh": self.delivered_kwh,
            "error_kh": self.error_kh,
            "absolute_error_kh": self.absolute_error_kh,
            "largest_error_k": self.largest_error_k,
            "seconds": self.seconds,
            "yesterday": self.yesterday,
        }

    def restore(self, data: object) -> None:
        """Pick the day so far and yesterday up again after a restart."""
        if not isinstance(data, dict):
            return
        try:
            self.day = str(data["day"]) if data.get("day") else None
            self.planned_kwh = float(data.get("planned_kwh", 0.0))
            self.delivered_kwh = float(data.get("delivered_kwh", 0.0))
            self.error_kh = float(data.get("error_kh", 0.0))
            self.absolute_error_kh = float(data.get("absolute_error_kh", 0.0))
            self.largest_error_k = float(data.get("largest_error_k", 0.0))
            self.seconds = float(data.get("seconds", 0.0))
        except TypeError, ValueError:
            return
        yesterday = data.get("yesterday")
        self.yesterday = yesterday if isinstance(yesterday, dict) else None
