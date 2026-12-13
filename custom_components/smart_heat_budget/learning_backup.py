"""Back up what was learned to a file, and put it back from such a file on request.

The `export_learning` action writes the heat budget, the flame history, the totals, the boiler
diagnostics, the mould risk and the block setpoint to a file in the configuration folder,
without the gateway address. The `restore_learning` action puts chosen parts of such a file
back, only for a file named by hand and only when forced. It also takes the export of SAT's
`export_learning` action: the controller takes nothing from SAT by itself.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .const import CONF_DEVICE, CONF_MINIMUM_SETPOINT, CONF_MQTT_TOPIC, DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


EXPORT_FORMAT = "smart-heat-budget-learning"
EXPORT_VERSION = 1
SAT_EXPORT_FORMAT = "sat-learning"
# The stores kept here (SAT keeps the same), and the block setpoint
RESTORABLE_STORES = ("heat_budget", "flame", "boiler_stats", "boiler_diagnostics", "mould")
BLOCK_SETPOINT = "block_setpoint"
RESTORABLE = (*RESTORABLE_STORES, BLOCK_SETPOINT)
# SAT's names in the stored flame history
RENAMED_FLAME = {"pwm_burns_cut_short": "block_burns_cut_short"}
# Where the boiler is reached stays out of a file that may be passed around
PRIVATE_DATA = (CONF_DEVICE, CONF_MQTT_TOPIC)


class ExportError(Exception):
    """The file is missing or is not an export of what was learned."""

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
        or export.get("format") not in (EXPORT_FORMAT, SAT_EXPORT_FORMAT)
        or not isinstance(export.get("stores"), dict)
    ):
        reason = "export_invalid"
        raise ExportError(reason)
    return export


def stored_data(name: str, data: dict[str, Any], *, sat: bool) -> dict[str, Any]:
    """Return the stored data of an export in this integration's names."""
    if sat and name == "flame":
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
            await store.async_save(
                stored_data(name, data, sat=export.get("format") == SAT_EXPORT_FORMAT)
            )
            restored.append(name)

    options, data = export.get("options"), export.get("data")
    setpoint = (options if isinstance(options, dict) else {}).get(
        CONF_MINIMUM_SETPOINT, (data if isinstance(data, dict) else {}).get(CONF_MINIMUM_SETPOINT)
    )
    if not isinstance(setpoint, int | float) or isinstance(setpoint, bool):
        setpoint = None
    if BLOCK_SETPOINT in parts and setpoint is not None:
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_MINIMUM_SETPOINT: setpoint}
        )
        restored.append(BLOCK_SETPOINT)

    _LOGGER.warning(
        "Restored from the %s export of %s: %s",
        "SAT" if export.get("format") == SAT_EXPORT_FORMAT else "learning",
        export.get("exported_at", "an unknown date"),
        ", ".join(restored) or "nothing",
    )
    if loaded:
        await hass.config_entries.async_setup(entry.entry_id)
    return restored


async def async_export_learning(hass: HomeAssistant, entry: ConfigEntry) -> Path:
    """Write what is stored now to the configuration folder and return the file's path."""
    stores: dict[str, Any] = {}
    for name in RESTORABLE_STORES:
        store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.{name}")
        if (data := await store.async_load()) is not None:
            stores[name] = data
    payload = {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "exported_at": dt_util.utcnow().isoformat(),
        "title": entry.title,
        "data": {key: value for key, value in entry.data.items() if key not in PRIVATE_DATA},
        "options": dict(entry.options),
        "stores": stores,
    }
    stamp = dt_util.now().strftime("%Y%m%d_%H%M")
    path = Path(hass.config.path(f"{DOMAIN}_export_{slugify(entry.title)}_{stamp}.json"))
    text = json.dumps(payload, ensure_ascii=False, indent=1, default=str)
    await hass.async_add_executor_job(path.write_text, text, "utf-8")
    return path
