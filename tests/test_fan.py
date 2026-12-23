"""Tests for fan preset control."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.smartthinq_sensors.fan import FAN_WRAPPER, LGEFanWrapper


async def test_unsupported_fan_preset_raises():
    """An unsupported preset must not silently report success."""
    api = SimpleNamespace(device=SimpleNamespace(fan_speeds=["Low"]))
    fan = LGEFanWrapper(api, FAN_WRAPPER)

    with pytest.raises(NotImplementedError):
        await fan.async_set_preset("Auto")


async def test_supported_fan_preset_delegates():
    """Supported presets still reach the device setter."""
    api = SimpleNamespace(device=SimpleNamespace(fan_speeds=["Low"]))
    setter = AsyncMock()
    fan = LGEFanWrapper(api, replace(FAN_WRAPPER, set_fanpreset_fn=setter))

    await fan.async_set_preset("Auto")

    setter.assert_awaited_once_with(api, "Auto")
