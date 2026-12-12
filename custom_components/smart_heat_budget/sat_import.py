"""Take over what SAT learned, so the switch from SAT starts where it left off.

On the first start the learned heat loss, flame history, running totals, boiler diagnostics and
mould risk of a SAT entry for the same boiler are copied, and so is the calibrated setpoint of
a block. SAT's files are only read: switching back to SAT finds them as they were.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.storage import Store

from .const import CONF_DEVICE, CONF_MINIMUM_SETPOINT, CONF_MODE, CONF_SAT_IMPORTED, DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

SAT_DOMAIN = "sat"
# The stores both integrations keep in the same format
SHARED_STORES = ("heat_budget", "flame", "boiler_stats", "boiler_diagnostics", "mould")

_LOGGER = logging.getLogger(__name__)


def find_sat_entry(hass: HomeAssistant, entry: ConfigEntry) -> ConfigEntry | None:
    """Return the SAT entry for the same boiler: the same connection, or the only one."""
    entries = hass.config_entries.async_entries(SAT_DOMAIN)
    same = [
        sat
        for sat in entries
        if sat.data.get(CONF_MODE) == entry.data.get(CONF_MODE)
        and sat.data.get(CONF_DEVICE) == entry.data.get(CONF_DEVICE)
    ]
    if len(same) == 1:
        return same[0]
    return entries[0] if len(entries) == 1 else None


async def async_import_sat_state(hass: HomeAssistant, entry: ConfigEntry) -> list[str]:
    """Copy SAT's learned state once; return what was copied."""
    if entry.data.get(CONF_SAT_IMPORTED):
        return []

    imported: list[str] = []
    options: dict[str, Any] = dict(entry.options)
    if (sat := find_sat_entry(hass, entry)) is not None:
        for name in SHARED_STORES:
            target: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.{name}")
            # What this entry learned itself is never overwritten
            if await target.async_load() is not None:
                continue
            source: Store[dict[str, Any]] = Store(hass, 1, f"{SAT_DOMAIN}.{sat.entry_id}.{name}")
            if (data := await source.async_load()) is None:
                continue
            await target.async_save(data)
            imported.append(name)

        setpoint = sat.options.get(CONF_MINIMUM_SETPOINT, sat.data.get(CONF_MINIMUM_SETPOINT))
        if setpoint is not None and CONF_MINIMUM_SETPOINT not in options:
            options[CONF_MINIMUM_SETPOINT] = setpoint
            imported.append(CONF_MINIMUM_SETPOINT)

        _LOGGER.info("Took over from SAT entry %s: %s", sat.title, ", ".join(imported) or "nothing")

    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_SAT_IMPORTED: True}, options=options
    )
    return imported
