"""Tests for restoring what SAT learned from its export, only when forced."""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.storage import Store
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_heat_budget.const import CONF_MINIMUM_SETPOINT, DOMAIN
from custom_components.smart_heat_budget.learning_backup import (
    ExportError,
    export_path,
    read_export,
)
from tests.const import DEFAULT_USER_DATA

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

EXPORT: dict[str, Any] = {
    "format": "sat-learning",
    "version": 1,
    "exported_at": "2026-12-12T20:30:00+00:00",
    "title": "Salon",
    "data": {"minimum_setpoint": 30},
    "options": {"minimum_setpoint": 33},
    "stores": {
        "heat_budget": {"theta": [0.082, 11.0]},
        "flame": {"pwm_burns_cut_short": [[1.0, True]], "average_on_time_seconds": 1800},
    },
}


async def write_export(hass: HomeAssistant, name: str, export: dict[str, Any]) -> None:
    path = Path(hass.config.path(name))
    await hass.async_add_executor_job(path.write_text, json.dumps(export), "utf-8")


async def setup_entry(hass: HomeAssistant) -> MockConfigEntry:
    hass.states.async_set("sensor.test_inside_sensor", "20.0")
    hass.states.async_set("sensor.test_outside_sensor", "5.0")
    entry = MockConfigEntry(domain=DOMAIN, data=DEFAULT_USER_DATA)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def restore(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    response = await hass.services.async_call(
        DOMAIN, "restore_from_sat_export", data, blocking=True, return_response=True
    )
    assert response is not None
    return dict(response)


async def test_the_chosen_parts_are_restored(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)
    await write_export(hass, "sat_export_salon.json", EXPORT)

    response = await restore(
        hass,
        {
            "config_entry_id": entry.entry_id,
            "file": "sat_export_salon.json",
            "force": True,
            "parts": ["flame", "block_setpoint"],
        },
    )
    await hass.async_block_till_done()

    assert response["restored"] == ["flame", "block_setpoint"]
    flame: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.flame")
    stored = await flame.async_load()
    assert stored is not None
    # SAT's name for the cut-short burns becomes this integration's
    assert "block_burns_cut_short" in stored
    assert entry.options[CONF_MINIMUM_SETPOINT] == 33
    assert entry.runtime_data.climate.minimum_setpoint_value == 33
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_the_heat_budget_survives_the_reload(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)
    await write_export(hass, "sat_export_salon.json", EXPORT)

    await restore(
        hass,
        {
            "config_entry_id": entry.entry_id,
            "file": "sat_export_salon.json",
            "force": True,
            "parts": ["heat_budget"],
        },
    )
    await hass.async_block_till_done()

    # The unload saved its own state first, so the restored file is not written over
    budget: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.heat_budget")
    assert await budget.async_load() == {"theta": [0.082, 11.0]}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_nothing_is_restored_without_force(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)
    await write_export(hass, "sat_export_salon.json", EXPORT)

    with pytest.raises(ServiceValidationError) as error:
        await restore(
            hass,
            {"config_entry_id": entry.entry_id, "file": "sat_export_salon.json", "force": False},
        )

    assert error.value.translation_key == "not_forced"
    flame: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.flame")
    stored = await flame.async_load()
    assert stored is None or "pwm_burns_cut_short" not in stored
    assert CONF_MINIMUM_SETPOINT not in entry.options
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_missing_file_is_reported(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)

    with pytest.raises(ServiceValidationError) as error:
        await restore(
            hass, {"config_entry_id": entry.entry_id, "file": "nothing.json", "force": True}
        )

    assert error.value.translation_key == "export_not_found"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_another_file_is_not_taken_for_an_export(hass: HomeAssistant) -> None:
    await write_export(hass, "other.json", {"format": "something"})

    with pytest.raises(ExportError) as error:
        await hass.async_add_executor_job(read_export, Path(hass.config.path("other.json")))

    assert error.value.reason == "export_invalid"


def test_only_the_configuration_folder_is_read(tmp_path: Path) -> None:
    assert export_path(str(tmp_path), "sat_export.json") == tmp_path / "sat_export.json"
    with pytest.raises(ExportError):
        export_path(str(tmp_path), "../secrets.yaml")
    with pytest.raises(ExportError):
        export_path(str(tmp_path), "folder/sat_export.json")


async def test_an_export_of_its_own_learning_restores(hass: HomeAssistant) -> None:
    entry = await setup_entry(hass)
    budget: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.heat_budget")

    await hass.services.async_call(
        DOMAIN,
        "export_learning",
        {"entity_id": entry.runtime_data.climate.entity_id},
        blocking=True,
    )

    def exports() -> list[str]:
        folder = Path(hass.config.config_dir)
        return [path.name for path in folder.glob(f"{DOMAIN}_export_*.json")]

    names = await hass.async_add_executor_job(exports)
    assert len(names) == 1
    exported = await hass.async_add_executor_job(
        Path(hass.config.path(names[0])).read_text, "utf-8"
    )
    export = json.loads(exported)
    assert export["format"] == "smart-heat-budget-learning"
    assert "device" not in export["data"]
    assert "heat_budget" in export["stores"]

    response = await hass.services.async_call(
        DOMAIN,
        "restore_learning",
        {
            "config_entry_id": entry.entry_id,
            "file": names[0],
            "force": True,
            "parts": ["heat_budget"],
        },
        blocking=True,
        return_response=True,
    )
    await hass.async_block_till_done()

    assert response is not None
    assert response["restored"] == ["heat_budget"]
    assert await budget.async_load() == export["stores"]["heat_budget"]
    assert await hass.config_entries.async_unload(entry.entry_id)
