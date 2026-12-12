from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .const import (
    MODE_ESPHOME,
    MODE_FAKE,
    MODE_MQTT_EMS,
    MODE_MQTT_OPENTHERM,
    MODE_SERIAL,
    MODE_SWITCH,
)
from .esphome import EspHomeCoordinator
from .fake import FakeCoordinator
from .mqtt.ems import EmsMqttCoordinator
from .mqtt.opentherm import OpenThermMqttCoordinator
from .serial import SerialCoordinator
from .switch import SwitchCoordinator

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.core import HomeAssistant

    from .coordinator import BoilerCoordinator


class CoordinatorFactory:
    @staticmethod
    def resolve(
        hass: HomeAssistant,
        mode: str,
        device: str,
        data: Mapping[str, Any],
        options: Mapping[str, Any] | None = None,
    ) -> BoilerCoordinator:
        if mode == MODE_FAKE:
            return FakeCoordinator(hass=hass, config_data=data, options=options)

        if mode == MODE_SWITCH:
            return SwitchCoordinator(hass=hass, entity_id=device, config_data=data, options=options)

        if mode == MODE_ESPHOME:
            return EspHomeCoordinator(
                hass=hass, device_id=device, config_data=data, options=options
            )

        if mode == MODE_MQTT_EMS:
            return EmsMqttCoordinator(
                hass=hass, device_id=device, config_data=data, options=options
            )

        if mode == MODE_MQTT_OPENTHERM:
            return OpenThermMqttCoordinator(
                hass=hass, device_id=device, config_data=data, options=options
            )

        if mode == MODE_SERIAL:
            return SerialCoordinator(hass=hass, port=device, config_data=data, options=options)

        msg = f"Invalid mode[{mode}]"
        raise ValueError(msg)
