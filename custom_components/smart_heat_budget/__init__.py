"""Smart Heat Budget Controller.

Heat budget control for underfloor heating with a gas boiler whose lowest power is above what the
house needs: it learns how much heat the house loses and burns it in long blocks at minimum
power. Built on the Smart Autotune Thermostat (SAT) by Alex Wijnholds and SAT v2 by Thiago
Bellini Ribeiro.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from .boiler_diagnostics import boiler_diagnostics_store
from .boiler_stats import boiler_stats_store
from .climate import HeatBudgetClimate
from .const import (
    CONF_DEVICE,
    CONF_MODE,
    DOMAIN,
    MODE_MQTT_EMS,
    MODE_MQTT_OPENTHERM,
    MODE_SERIAL,
    SETUP_FAILED_ISSUE_DELAY,
)
from .coordinator_factory import CoordinatorFactory
from .entity_ids import async_keep_english_entity_ids
from .flame import flame_store
from .heat_budget import heat_budget_store
from .loop_measurement import loop_measurement_store
from .mould import mould_store
from .mqtt import mqtt_store
from .mqtt.ems import EmsMqttCoordinator
from .mqtt.opentherm import OpenThermMqttCoordinator
from .sat_import import async_import_sat_state
from .serial import id_scan_store
from .services import async_setup_services

if TYPE_CHECKING:
    from homeassistant.core import Event, HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .coordinator import BoilerCoordinator

_LOGGER: logging.Logger = logging.getLogger(__name__)
PLATFORMS = [
    Platform.CLIMATE,
    Platform.SENSOR,
    Platform.NUMBER,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
]


@dataclass
class RuntimeData:
    coordinator: BoilerCoordinator
    climate: HeatBudgetClimate


type HeatBudgetConfigEntry = ConfigEntry[RuntimeData]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: HeatBudgetConfigEntry) -> bool:
    """Set up the boiler connection, the thermostat and its entities."""
    await async_import_sat_state(hass, entry)

    coordinator = CoordinatorFactory().resolve(
        hass=hass,
        data=entry.data,
        options=entry.options,
        mode=entry.data[CONF_MODE],
        device=entry.data[CONF_DEVICE],
    )

    async def async_remove_coordinator() -> None:
        await coordinator.async_will_remove_from_hass()

    entry.async_on_unload(async_remove_coordinator)

    issue_id = f"setup_failed_{entry.entry_id}"
    try:
        await coordinator.async_setup()
    except ConfigEntryNotReady as exception:
        # MQTT can take a while to connect at boot, so only a lasting failure is a repair issue
        failing_since = hass.data.setdefault(DOMAIN, {}).setdefault(issue_id, dt_util.utcnow())
        if dt_util.utcnow() - failing_since >= SETUP_FAILED_ISSUE_DELAY:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                config_entry_id=entry.entry_id,
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key="setup_failed",
                translation_placeholders={"title": entry.title, "error": str(exception)},
            )
        raise

    hass.data.get(DOMAIN, {}).pop(issue_id, None)
    ir.async_delete_issue(hass, DOMAIN, issue_id)

    climate = HeatBudgetClimate(coordinator, entry, hass.config.units.temperature_unit)
    entry.runtime_data = RuntimeData(coordinator=coordinator, climate=climate)

    async def async_stop(_event: Event) -> None:
        await async_release_control(entry)

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, async_stop))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # A non-English system names new entities in its own language
    await async_keep_english_entity_ids(hass, entry)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: HeatBudgetConfigEntry) -> bool:
    """Hand the boiler back and unload the entities."""
    await async_release_control(entry)

    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_release_control(entry: HeatBudgetConfigEntry) -> None:
    """Hand the boiler back once the running calibration and control loop have finished."""
    await entry.runtime_data.climate.async_cancel_calibration()
    await entry.runtime_data.climate.async_stop_control()
    await entry.runtime_data.climate.async_save_learning()
    await entry.runtime_data.coordinator.async_release_control()


async def async_remove_entry(hass: HomeAssistant, entry: HeatBudgetConfigEntry) -> None:
    """Remove what the entry stored."""
    hass.data.get(DOMAIN, {}).pop(f"setup_failed_{entry.entry_id}", None)
    await flame_store(hass, entry.entry_id).async_remove()
    await heat_budget_store(hass, entry.entry_id).async_remove()
    await boiler_stats_store(hass, entry.entry_id).async_remove()
    await boiler_diagnostics_store(hass, entry.entry_id).async_remove()
    await loop_measurement_store(hass, entry.entry_id).async_remove()
    await mould_store(hass, entry.entry_id).async_remove()
    if entry.data.get(CONF_MODE) == MODE_SERIAL:
        await id_scan_store(hass, entry.data[CONF_DEVICE]).async_remove()

    mqtt_coordinators = {
        MODE_MQTT_EMS: EmsMqttCoordinator,
        MODE_MQTT_OPENTHERM: OpenThermMqttCoordinator,
    }
    if (coordinator_class := mqtt_coordinators.get(entry.data.get(CONF_MODE))) is not None:
        await mqtt_store(hass, coordinator_class, entry.data[CONF_DEVICE]).async_remove()
