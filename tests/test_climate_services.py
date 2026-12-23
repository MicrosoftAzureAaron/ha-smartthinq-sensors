"""Tests for climate service input validation."""

from unittest.mock import Mock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import voluptuous as vol

from custom_components.smartthinq_sensors import climate
from custom_components.smartthinq_sensors.const import DOMAIN, LGE_DEVICES


@pytest.mark.parametrize("value", [60, "60", "not a duration"])
async def test_registered_sleep_timer_schema(hass, value):
    """The actual registered schema accepts numeric text, not arbitrary text."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    hass.data[DOMAIN] = {LGE_DEVICES: {}}
    platform = Mock()

    with patch.object(climate, "current_platform") as current_platform:
        current_platform.get.return_value = platform
        await climate.async_setup_entry(hass, entry, Mock())

    _, schema, _ = platform.async_register_entity_service.call_args.args
    validate = vol.Schema(schema)
    if value == "not a duration":
        with pytest.raises(vol.Invalid):
            validate({"sleep_time": value})
    else:
        assert validate({"sleep_time": value}) == {"sleep_time": 60}
