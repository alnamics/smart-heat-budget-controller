"""Take over what SAT learned, so the switch from SAT starts where it left off.

On the first start the learned heat loss, flame history, running totals, boiler diagnostics and
mould risk of a SAT entry for the same boiler are copied, and so is the calibrated setpoint of
a block. SAT's files are only read: switching back to SAT finds them as they were.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.storage import Store

from .const import (
    CONF_DEVICE,
    CONF_HUMIDITY_SENSOR_ENTITY_ID,
    CONF_INSIDE_SENSOR_ENTITY_ID,
    CONF_KEEP_HEATING_BETWEEN_BLOCKS,
    CONF_LEARN_ONLY,
    CONF_MANUFACTURER,
    CONF_MINIMUM_SETPOINT,
    CONF_MODE,
    CONF_MQTT_TOPIC,
    CONF_NAME,
    CONF_OUTSIDE_SENSOR_ENTITY_ID,
    CONF_ROOMS,
    CONF_SAT_IMPORTED,
    CONF_THERMOSTAT,
    DOMAIN,
    MODE_ESPHOME,
    MODE_MQTT_EMS,
    MODE_MQTT_OPENTHERM,
    MODE_SERIAL,
    MODE_SWITCH,
    OPTIONS_DEFAULTS,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

SAT_DOMAIN = "sat"
# The stores both integrations keep in the same format
SHARED_STORES = ("heat_budget", "flame", "boiler_stats", "boiler_diagnostics", "mould")

# The connections both integrations share; SAT's simulator has no counterpart
SHARED_MODES = (MODE_SERIAL, MODE_MQTT_OPENTHERM, MODE_MQTT_EMS, MODE_ESPHOME, MODE_SWITCH)
SHARED_DATA = (
    CONF_MODE,
    CONF_DEVICE,
    CONF_MQTT_TOPIC,
    CONF_NAME,
    CONF_MANUFACTURER,
    CONF_INSIDE_SENSOR_ENTITY_ID,
    CONF_OUTSIDE_SENSOR_ENTITY_ID,
    CONF_HUMIDITY_SENSOR_ENTITY_ID,
    CONF_THERMOSTAT,
    CONF_MINIMUM_SETPOINT,
)
# SAT's names for settings this integration renamed
RENAMED_DATA = {"secondary_climates": CONF_ROOMS}
RENAMED_OPTIONS = {
    "keep_heating_in_pwm_off": CONF_KEEP_HEATING_BETWEEN_BLOCKS,
    "simulation": CONF_LEARN_ONLY,
}

_LOGGER = logging.getLogger(__name__)


def sat_settings(sat: ConfigEntry) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the connection and the settings of a SAT entry in this integration's names.

    Settings without a counterpart here (the heating curve, the PID, PWM) are left out.
    """
    data = {key: sat.data[key] for key in SHARED_DATA if key in sat.data}
    for old, new in RENAMED_DATA.items():
        if old in sat.data:
            data[new] = list(sat.data[old] or [])
    options = {key: value for key, value in sat.options.items() if key in OPTIONS_DEFAULTS}
    for old, new in RENAMED_OPTIONS.items():
        if old in sat.options:
            options[new] = sat.options[old]
    if (setpoint := sat.options.get(CONF_MINIMUM_SETPOINT)) is not None:
        options[CONF_MINIMUM_SETPOINT] = setpoint
    return data, options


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
