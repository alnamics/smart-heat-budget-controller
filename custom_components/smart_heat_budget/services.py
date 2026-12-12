"""Services of the thermostat."""

from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import service

from .const import DOMAIN, SERVICE_MEASURE_LOOPS


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_MEASURE_LOOPS,
        entity_domain=CLIMATE_DOMAIN,
        schema=None,
        func="async_measure_loops",
    )
