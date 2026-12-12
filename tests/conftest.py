"""Fixtures for testing."""

import asyncio
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry, assert_setup_component

from custom_components.smart_heat_budget.const import DOMAIN
from custom_components.smart_heat_budget.fake import FakeCoordinator
from tests.const import DEFAULT_USER_DATA

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from homeassistant.core import HomeAssistant

    from custom_components.smart_heat_budget import HeatBudgetConfigEntry
    from custom_components.smart_heat_budget.climate import HeatBudgetClimate


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Keep files Home Assistant writes, such as blueprints, out of the repository."""
    return hass_tmp_config_dir


@pytest.fixture
async def instant_mqtt_command_delay(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> AsyncGenerator[None]:
    async def sleep(_delay: float) -> None:
        pass

    monkeypatch.setattr(
        "custom_components.smart_heat_budget.mqtt.asyncio", SimpleNamespace(sleep=sleep)
    )
    yield

    # The MQTT client misc timer stops on its first run against the paho mock,
    # one second after it starts
    await asyncio.sleep(1.1)
    await hass.async_block_till_done()


@pytest.fixture
async def entry(
    hass: HomeAssistant,
    domains: list[tuple[str, int]],
    data: dict[str, Any],
    options: dict[str, Any],
    config: dict[str, Any],
) -> MockConfigEntry:
    """Set up the given integrations and add a config entry."""
    for domain, count in domains:
        with assert_setup_component(count, domain):
            assert await async_setup_component(hass, domain, config)

        await hass.async_block_till_done()

    await hass.async_start()
    await hass.async_block_till_done()

    user_data = DEFAULT_USER_DATA.copy()
    user_data.update(data)

    config_entry = MockConfigEntry(domain=DOMAIN, data=user_data, options=options)
    await hass.config_entries.async_add(config_entry)

    return config_entry


@pytest.fixture
async def climate(entry: HeatBudgetConfigEntry) -> HeatBudgetClimate:
    return entry.runtime_data.climate


@pytest.fixture
async def coordinator(entry: HeatBudgetConfigEntry) -> FakeCoordinator:
    coordinator = entry.runtime_data.coordinator
    assert isinstance(coordinator, FakeCoordinator)
    return coordinator
