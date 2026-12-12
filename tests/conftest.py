"""Fixtures for testing."""

import pytest


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Keep files Home Assistant writes, such as blueprints, out of the repository."""
    return hass_tmp_config_dir
