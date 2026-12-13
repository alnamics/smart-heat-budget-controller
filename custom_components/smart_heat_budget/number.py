from __future__ import annotations

from typing import TYPE_CHECKING, override

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfTemperature, UnitOfVolume

from .const import CONF_GAS_METER_ENTITY_ID
from .entity import BoilerEntity, ClimateBoundEntity

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import HeatBudgetConfigEntry
    from .climate import HeatBudgetClimate
    from .coordinator import BoilerCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    _hass: HomeAssistant,
    config_entry: HeatBudgetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = config_entry.runtime_data.coordinator
    climate = config_entry.runtime_data.climate

    # Without a gas meter entity the meter can be read by hand
    if not config_entry.options.get(CONF_GAS_METER_ENTITY_ID):
        async_add_entities([GasMeterReadingEntity(coordinator, config_entry, climate)])

    if coordinator.supports_hot_water_setpoint_management:
        async_add_entities([HotWaterSetpointEntity(coordinator, config_entry)])


class HotWaterSetpointEntity(BoilerEntity, NumberEntity):
    _attr_translation_key = "hot_water_setpoint"
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: BoilerCoordinator, config_entry: ConfigEntry) -> None:
        super().__init__(coordinator, config_entry)

        self._attr_unique_id = f"{config_entry.entry_id}-boiler-dhw-setpoint"

    @override
    @property
    def available(self) -> bool:
        """Return availability of the sensor."""
        return self._coordinator.online and self._coordinator.hot_water_setpoint is not None

    @override
    def _update_attrs(self) -> None:
        self._attr_native_value = self._coordinator.hot_water_setpoint
        self._attr_native_min_value = self._coordinator.minimum_hot_water_setpoint
        self._attr_native_max_value = self._coordinator.maximum_hot_water_setpoint

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Update the setpoint."""
        await self._coordinator.async_set_control_hot_water_setpoint(value)


class GasMeterReadingEntity(ClimateBoundEntity, NumberEntity):
    """Type the gas meter's reading in; two readings days apart correct the burner power."""

    _attr_translation_key = "gas_meter_reading"
    _attr_device_class = NumberDeviceClass.GAS
    _attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 9999999
    _attr_native_step = 0.001
    _attr_icon = "mdi:meter-gas-outline"

    def __init__(
        self, coordinator: BoilerCoordinator, config_entry: ConfigEntry, climate: HeatBudgetClimate
    ) -> None:
        super().__init__(coordinator, config_entry, climate)

        self._attr_unique_id = f"{config_entry.entry_id}-gas-meter-reading"

    @override
    def _update_attrs(self) -> None:
        readings = self._climate.gas_readings
        self._attr_native_value = readings.last_reading
        self._attr_extra_state_attributes = readings.attributes

    @override
    async def async_set_native_value(self, value: float) -> None:
        self._climate.record_gas_meter_reading(value)
        self._update_attrs()
        self.async_write_ha_state()
