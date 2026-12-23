"""Tests for AC bell-sound control."""

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.smartthinq_sensors.wideq.devices.ac import AirConditionerDevice


@pytest.mark.parametrize(
    ("enabled", "expected_mode"),
    [(True, "@BUZZER_ON"), (False, "@BUZZER_OFF")],
)
async def test_set_bell_sound_uses_model_mode(
    enabled: bool, expected_mode: str
) -> None:
    """Send the matching on/off value through the model's basic control."""
    device = AirConditionerDevice.__new__(AirConditionerDevice)
    device.__dict__["is_bell_sound_supported"] = True
    device._model_info = Mock()
    device._model_info.enum_value.return_value = expected_mode
    device._get_cmd_keys = Mock(return_value=["control", "basic", "bell"])
    device.set = AsyncMock()

    await device.set_bell_sound(enabled)

    device.set.assert_awaited_once_with(
        "control", "basic", key="bell", value=expected_mode
    )


async def test_set_bell_sound_rejects_unsupported_model() -> None:
    """Avoid sending a command if the model does not advertise the feature."""
    device = AirConditionerDevice.__new__(AirConditionerDevice)
    device.__dict__["is_bell_sound_supported"] = False
    device.set = AsyncMock()

    with pytest.raises(ValueError, match="not supported"):
        await device.set_bell_sound(True)

    device.set.assert_not_awaited()
