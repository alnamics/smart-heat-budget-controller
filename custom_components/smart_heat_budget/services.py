"""Services of the thermostat."""

from __future__ import annotations

from typing import TYPE_CHECKING

import probatio as vol
from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import service

from .const import (
    DOMAIN,
    SERVICE_EXPORT_LEARNING,
    SERVICE_MEASURE_LOOPS,
    SERVICE_RESTORE_FROM_SAT_EXPORT,
    SERVICE_RESTORE_LEARNING,
)
from .learning_backup import (
    RESTORABLE,
    ExportError,
    async_restore_from_export,
    export_path,
    read_export,
)

if TYPE_CHECKING:
    from homeassistant.core import ServiceResponse
    from homeassistant.util.json import JsonValueType

ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_FILE = "file"
ATTR_PARTS = "parts"
ATTR_FORCE = "force"

RESTORE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_FILE): cv.string,
        vol.Required(ATTR_FORCE): cv.boolean,
        vol.Optional(ATTR_PARTS, default=list(RESTORABLE)): vol.All(
            cv.ensure_list, [vol.In(RESTORABLE)]
        ),
    }
)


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
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_EXPORT_LEARNING,
        entity_domain=CLIMATE_DOMAIN,
        schema=None,
        func="async_export_learning",
    )

    async def async_restore(call: ServiceCall) -> ServiceResponse:
        # What was learned here is replaced, so nothing happens without an explicit yes
        if not call.data[ATTR_FORCE]:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_forced")
        entry = hass.config_entries.async_get_entry(call.data[ATTR_CONFIG_ENTRY_ID])
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="entry_not_found"
            )
        try:
            path = export_path(hass.config.config_dir, call.data[ATTR_FILE])
            export = await hass.async_add_executor_job(read_export, path)
        except ExportError as error:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=error.reason,
                translation_placeholders={"file": call.data[ATTR_FILE]},
            ) from error
        restored = await async_restore_from_export(hass, entry, export, call.data[ATTR_PARTS])
        parts: list[JsonValueType] = [*restored]
        return {"restored": parts, "exported_at": str(export.get("exported_at"))}

    # The SAT name stays for the files and automations that use it
    for name in (SERVICE_RESTORE_LEARNING, SERVICE_RESTORE_FROM_SAT_EXPORT):
        hass.services.async_register(
            DOMAIN,
            name,
            async_restore,
            schema=RESTORE_SCHEMA,
            supports_response=SupportsResponse.OPTIONAL,
        )
