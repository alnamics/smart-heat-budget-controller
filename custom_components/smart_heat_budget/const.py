"""Constants of the Smart Heat Budget Controller."""

from __future__ import annotations

from enum import StrEnum

DOMAIN = "smart_heat_budget"
NAME = "Smart Heat Budget Controller"


class BlockStatus(StrEnum):
    """Whether the heat budget burns a block right now."""

    ON = "on"
    OFF = "off"
