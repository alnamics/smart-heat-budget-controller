"""Take settings over from SAT, and in an emergency restore what SAT learned from its export.

Setting up from a SAT entry copies only its connection and settings: the heat budget learns
the house from scratch. SAT's `export_learning` action writes what it learned to a file; the
`restore_from_sat_export` action puts chosen parts of it back, when something went wrong.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntryState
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


EXPORT_FORMAT = "sat-learning"
# The stores both integrations keep, and the block setpoint SAT calibrated
RESTORABLE_STORES = ("heat_budget", "flame", "boiler_stats", "boiler_diagnostics", "mould")
BLOCK_SETPOINT = "block_setpoint"
RESTORABLE = (*RESTORABLE_STORES, BLOCK_SETPOINT)
# SAT's names in the stored flame history
RENAMED_FLAME = {"pwm_burns_cut_short": "block_burns_cut_short"}


class ExportError(Exception):
    """The file is missing or is not an export of SAT's learning."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def export_path(config_dir: str, name: str) -> Path:
    """Return the path of an export in the configuration folder; nothing outside it."""
    folder = Path(config_dir).resolve()
    path = (folder / name).resolve()
    if path.parent != folder:
        reason = "export_outside_config"
        raise ExportError(reason)
    return path


def read_export(path: Path) -> dict[str, Any]:
    """Read and check an export; runs in the executor."""
    try:
        export = json.loads(path.read_text("utf-8"))
    except FileNotFoundError as error:
        reason = "export_not_found"
        raise ExportError(reason) from error
    except (OSError, ValueError) as error:
        reason = "export_invalid"
        raise ExportError(reason) from error
    if (
        not isinstance(export, dict)
        or export.get("format") != EXPORT_FORMAT
        or not isinstance(export.get("stores"), dict)
    ):
        reason = "export_invalid"
        raise ExportError(reason)
    return export


def stored_data(name: str, data: dict[str, Any]) -> dict[str, Any]:
    """Return SAT's stored data in this integration's names."""
    if name == "flame":
        return {RENAMED_FLAME.get(key, key): value for key, value in data.items()}
    return data


async def async_restore_from_export(
    hass: HomeAssistant, entry: ConfigEntry, export: dict[str, Any], parts: list[str]
) -> list[str]:
    """Put the chosen parts of an export back and return those it held.

    The entry is unloaded first, so its own state is not saved over the restored one on the
    way out, and set up again afterwards.
    """
    loaded = entry.state is ConfigEntryState.LOADED
    if loaded:
        await hass.config_entries.async_unload(entry.entry_id)

    restored: list[str] = []
    stores = export["stores"]
    for name in RESTORABLE_STORES:
        if name in parts and isinstance(data := stores.get(name), dict):
            store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.{name}")
            await store.async_save(stored_data(name, data))
            restored.append(name)

    setpoint = (export.get("options") or {}).get(
        CONF_MINIMUM_SETPOINT, (export.get("data") or {}).get(CONF_MINIMUM_SETPOINT)
    )
    if BLOCK_SETPOINT in parts and setpoint is not None:
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_MINIMUM_SETPOINT: setpoint}
        )
        restored.append(BLOCK_SETPOINT)

    _LOGGER.warning(
        "Restored from the SAT export of %s: %s",
        export.get("exported_at", "an unknown date"),
        ", ".join(restored) or "nothing",
    )
    if loaded:
        await hass.config_entries.async_setup(entry.entry_id)
    return restored
