"""Shared test constants."""

from custom_components.smart_heat_budget.const import (
    CONF_DEVICE,
    CONF_INSIDE_SENSOR_ENTITY_ID,
    CONF_MODE,
    CONF_NAME,
    CONF_OUTSIDE_SENSOR_ENTITY_ID,
    MODE_FAKE,
)

DEFAULT_USER_DATA = {
    CONF_MODE: MODE_FAKE,
    CONF_NAME: "Test",
    CONF_DEVICE: None,
    CONF_INSIDE_SENSOR_ENTITY_ID: "sensor.test_inside_sensor",
    CONF_OUTSIDE_SENSOR_ENTITY_ID: "sensor.test_outside_sensor",
}
