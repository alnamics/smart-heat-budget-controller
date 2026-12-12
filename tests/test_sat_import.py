"""Tests for taking over what SAT learned."""

from typing import TYPE_CHECKING, Any

from homeassistant.helpers.storage import Store
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_heat_budget.const import (
    CONF_DEVICE,
    CONF_MINIMUM_SETPOINT,
    CONF_MODE,
    CONF_SAT_IMPORTED,
    DOMAIN,
    MODE_SERIAL,
)
from custom_components.smart_heat_budget.sat_import import async_import_sat_state

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

SERIAL = {CONF_MODE: MODE_SERIAL, CONF_DEVICE: "socket://otgw:25238"}


def store(hass: HomeAssistant, key: str) -> Store[dict[str, Any]]:
    return Store(hass, 1, key)


async def test_the_learned_state_is_copied_once(hass: HomeAssistant) -> None:
    sat = MockConfigEntry(domain="sat", data=SERIAL, options={CONF_MINIMUM_SETPOINT: 33})
    sat.add_to_hass(hass)
    await store(hass, f"sat.{sat.entry_id}.heat_budget").async_save({"theta": [0.08, 11.0]})
    await store(hass, f"sat.{sat.entry_id}.flame").async_save({"starts": 4})
    entry = MockConfigEntry(domain=DOMAIN, data=SERIAL)
    entry.add_to_hass(hass)
    # What this entry already learned stays
    await store(hass, f"{DOMAIN}.{entry.entry_id}.flame").async_save({"starts": 9})

    imported = await async_import_sat_state(hass, entry)

    assert imported == ["heat_budget", CONF_MINIMUM_SETPOINT]
    assert await store(hass, f"{DOMAIN}.{entry.entry_id}.heat_budget").async_load() == {
        "theta": [0.08, 11.0]
    }
    assert await store(hass, f"{DOMAIN}.{entry.entry_id}.flame").async_load() == {"starts": 9}
    assert entry.options[CONF_MINIMUM_SETPOINT] == 33
    assert entry.data[CONF_SAT_IMPORTED]
    # SAT keeps its own files for a switch back
    assert await store(hass, f"sat.{sat.entry_id}.flame").async_load() == {"starts": 4}

    assert await async_import_sat_state(hass, entry) == []


async def test_without_sat_nothing_is_copied(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data=SERIAL)
    entry.add_to_hass(hass)

    assert await async_import_sat_state(hass, entry) == []
    assert entry.data[CONF_SAT_IMPORTED]
    assert CONF_MINIMUM_SETPOINT not in entry.options


async def test_a_sat_entry_for_another_boiler_is_left_alone(hass: HomeAssistant) -> None:
    for device in ("socket://a:1", "socket://b:2"):
        MockConfigEntry(
            domain="sat", data={CONF_MODE: MODE_SERIAL, CONF_DEVICE: device}
        ).add_to_hass(hass)
    entry = MockConfigEntry(domain=DOMAIN, data=SERIAL)
    entry.add_to_hass(hass)

    assert await async_import_sat_state(hass, entry) == []
