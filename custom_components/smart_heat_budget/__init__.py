"""Smart Heat Budget Controller.

Heat budget control for underfloor heating with a gas boiler whose lowest power is above what the
house needs: it learns how much heat the house loses and burns it in long blocks at minimum
power. Built on the Smart Autotune Thermostat (SAT) by Alex Wijnholds and SAT v2 by Thiago
Bellini Ribeiro.

The learning and monitoring modules are in place; the thermostat entity and the boiler
connections follow, so for now the integration loads without creating anything.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers import config_validation as cv

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)


async def async_setup(_hass: HomeAssistant, _config: ConfigType) -> bool:
    """Set up the integration; nothing to do until the thermostat is added."""
    return True
