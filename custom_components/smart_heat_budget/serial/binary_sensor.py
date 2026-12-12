"""Binary sensors of the OpenTherm Gateway over serial or network."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, override

from homeassistant.components.binary_sensor import (
    ENTITY_ID_FORMAT,
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.helpers.entity import async_generate_entity_id
from pyotgw.vars import (
    BOILER,
    DATA_MASTER_CH2_ENABLED,
    DATA_MASTER_CH_ENABLED,
    DATA_MASTER_COOLING_ENABLED,
    DATA_MASTER_DHW_ENABLED,
    DATA_MASTER_OTC_ENABLED,
    DATA_REMOTE_RW_DHW,
    DATA_REMOTE_RW_MAX_CH,
    DATA_REMOTE_TRANSFER_DHW,
    DATA_REMOTE_TRANSFER_MAX_CH,
    DATA_ROVRD_AUTO_PRIO,
    DATA_ROVRD_MAN_PRIO,
    DATA_SLAVE_AIR_PRESS_FAULT,
    DATA_SLAVE_CH2_ACTIVE,
    DATA_SLAVE_CH2_PRESENT,
    DATA_SLAVE_CH_ACTIVE,
    DATA_SLAVE_CONTROL_TYPE,
    DATA_SLAVE_COOLING_ACTIVE,
    DATA_SLAVE_COOLING_SUPPORTED,
    DATA_SLAVE_DHW_ACTIVE,
    DATA_SLAVE_DHW_CONFIG,
    DATA_SLAVE_DHW_PRESENT,
    DATA_SLAVE_DIAG_IND,
    DATA_SLAVE_FAULT_IND,
    DATA_SLAVE_FLAME_ON,
    DATA_SLAVE_GAS_FAULT,
    DATA_SLAVE_LOW_WATER_PRESS,
    DATA_SLAVE_MASTER_LOW_OFF_PUMP,
    DATA_SLAVE_REMOTE_RESET,
    DATA_SLAVE_SERVICE_REQ,
    DATA_SLAVE_WATER_OVERTEMP,
    OTGW,
    OTGW_GPIO_A_STATE,
    OTGW_GPIO_B_STATE,
    OTGW_IGNORE_TRANSITIONS,
    OTGW_OVRD_HB,
    OTGW_THRM_DETECT,
    THERMOSTAT,
)

from ..const import (
    CONF_NAME,
)
from ..entity import BoilerEntity
from . import TRANSLATE_SOURCE

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .. import HeatBudgetConfigEntry
    from . import SerialCoordinator

_LOGGER = logging.getLogger(__name__)


class BinarySensorInfo:
    def __init__(
        self,
        device_class: BinarySensorDeviceClass | None,
        status_sources: list[str],
    ) -> None:
        self.device_class = device_class
        self.status_sources = status_sources


BINARY_SENSOR_INFO: dict[str, BinarySensorInfo] = {
    DATA_MASTER_CH_ENABLED: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_MASTER_DHW_ENABLED: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_MASTER_COOLING_ENABLED: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_MASTER_OTC_ENABLED: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_MASTER_CH2_ENABLED: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_SLAVE_FAULT_IND: BinarySensorInfo(BinarySensorDeviceClass.PROBLEM, [BOILER, THERMOSTAT]),
    DATA_SLAVE_CH_ACTIVE: BinarySensorInfo(BinarySensorDeviceClass.HEAT, [BOILER, THERMOSTAT]),
    DATA_SLAVE_DHW_ACTIVE: BinarySensorInfo(BinarySensorDeviceClass.HEAT, [BOILER, THERMOSTAT]),
    DATA_SLAVE_FLAME_ON: BinarySensorInfo(BinarySensorDeviceClass.HEAT, [BOILER, THERMOSTAT]),
    DATA_SLAVE_COOLING_ACTIVE: BinarySensorInfo(BinarySensorDeviceClass.COLD, [BOILER, THERMOSTAT]),
    DATA_SLAVE_CH2_ACTIVE: BinarySensorInfo(BinarySensorDeviceClass.HEAT, [BOILER, THERMOSTAT]),
    DATA_SLAVE_DIAG_IND: BinarySensorInfo(BinarySensorDeviceClass.PROBLEM, [BOILER, THERMOSTAT]),
    DATA_SLAVE_DHW_PRESENT: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_SLAVE_CONTROL_TYPE: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_SLAVE_COOLING_SUPPORTED: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_SLAVE_DHW_CONFIG: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_SLAVE_MASTER_LOW_OFF_PUMP: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_SLAVE_CH2_PRESENT: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_SLAVE_SERVICE_REQ: BinarySensorInfo(BinarySensorDeviceClass.PROBLEM, [BOILER, THERMOSTAT]),
    DATA_SLAVE_REMOTE_RESET: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_SLAVE_LOW_WATER_PRESS: BinarySensorInfo(
        BinarySensorDeviceClass.PROBLEM, [BOILER, THERMOSTAT]
    ),
    DATA_SLAVE_GAS_FAULT: BinarySensorInfo(BinarySensorDeviceClass.PROBLEM, [BOILER, THERMOSTAT]),
    DATA_SLAVE_AIR_PRESS_FAULT: BinarySensorInfo(
        BinarySensorDeviceClass.PROBLEM, [BOILER, THERMOSTAT]
    ),
    DATA_SLAVE_WATER_OVERTEMP: BinarySensorInfo(
        BinarySensorDeviceClass.PROBLEM, [BOILER, THERMOSTAT]
    ),
    DATA_REMOTE_TRANSFER_DHW: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_REMOTE_TRANSFER_MAX_CH: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_REMOTE_RW_DHW: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_REMOTE_RW_MAX_CH: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_ROVRD_MAN_PRIO: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    DATA_ROVRD_AUTO_PRIO: BinarySensorInfo(None, [BOILER, THERMOSTAT]),
    OTGW_GPIO_A_STATE: BinarySensorInfo(None, [OTGW]),
    OTGW_GPIO_B_STATE: BinarySensorInfo(None, [OTGW]),
    OTGW_IGNORE_TRANSITIONS: BinarySensorInfo(None, [OTGW]),
    OTGW_OVRD_HB: BinarySensorInfo(None, [OTGW]),
}


async def async_setup_entry(
    coordinator: SerialCoordinator,
    config_entry: HeatBudgetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    has_thermostat = coordinator.data[OTGW].get(OTGW_THRM_DETECT) != "D"

    # Create a list of entities to be added
    entities = []

    # Iterate through sensor information
    for key, info in BINARY_SENSOR_INFO.items():
        # Check if the sensor should be added based on its availability and thermostat presence
        for source in info.status_sources:
            if source == THERMOSTAT and has_thermostat is False:
                continue

            if coordinator.data[source].get(key) is not None:
                entities.append(BinarySensor(coordinator, config_entry, info, key, source))

    # Add all devices
    async_add_entities(entities)


class BinarySensor(BoilerEntity, BinarySensorEntity):
    _attr_should_poll = False

    def __init__(
        self,
        coordinator: SerialCoordinator,
        config_entry: ConfigEntry,
        info: BinarySensorInfo,
        key: str,
        source: str,
    ) -> None:
        super().__init__(coordinator, config_entry)

        self.entity_id = async_generate_entity_id(
            ENTITY_ID_FORMAT,
            f"{config_entry.data[CONF_NAME].lower()}_{source}_{key}",
            hass=coordinator.hass,
        )

        self._key = key
        self._source = source
        self._config_entry = config_entry
        self._attr_unique_id = f"{config_entry.entry_id}-{source}-{key}"
        self._attr_device_class = info.device_class
        self._attr_translation_key = key

        if (source_name := TRANSLATE_SOURCE[source]) is not None:
            self._attr_translation_placeholders = {"source": source_name}

    @override
    @property
    def available(self) -> bool:
        """Return availability of the sensor."""
        return self._coordinator.data[self._source].get(self._key) is not None

    @override
    def _update_attrs(self) -> None:
        self._attr_is_on = self._coordinator.data[self._source].get(self._key)
