"""Tests for washer chime-volume controls."""

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.smartthinq_sensors.wideq.const import WashDeviceFeatures
from custom_components.smartthinq_sensors.wideq.device_info import (
    DeviceInfo,
    DeviceType,
)
from custom_components.smartthinq_sensors.wideq.devices.washerDryer import (
    WMDevice,
    WMStatus,
)
from custom_components.smartthinq_sensors.wideq.model_info import ModelInfoV2


@pytest.fixture
def washer() -> WMDevice:
    """Build a washer model that supports three chime levels."""
    device = WMDevice(
        Mock(),
        DeviceInfo({"deviceId": "test-washer", "deviceType": DeviceType.WASHER}),
    )
    device._model_info = ModelInfoV2(
        {
            "MonitoringValue": {
                "buzzer": {
                    "dataType": "enum",
                    "valueMapping": {
                        "BUZZER_OFF": {"label": "BUZZER_OFF"},
                        "BUZZER_1": {"label": "BUZZER_1"},
                        "BUZZER_3": {"label": "BUZZER_3"},
                    },
                }
            }
        }
    )
    return device


def test_available_chime_levels_are_limited_to_model_options(washer: WMDevice) -> None:
    """Only show volume levels defined by the device profile."""
    assert washer.buzzer_levels == ["Off", "Low", "High"]


def test_chime_status_uses_select_option_names(washer: WMDevice) -> None:
    """Translate the live device value to the same options shown in HA."""
    state = WMStatus(washer, {"buzzer": "BUZZER_3"})
    assert state.device_features[WashDeviceFeatures.BUZZERLEVEL] == "High"


async def test_set_chime_level_sends_matching_virtual_control(washer: WMDevice) -> None:
    """Dispatch the model's corresponding control for a valid option."""
    washer._get_cmd_keys = Mock(return_value=["control", "command", None])
    washer.set = AsyncMock()

    await washer.set_buzzer_level("High")

    washer.set.assert_awaited_once_with("control", "command")
    washer._get_cmd_keys.assert_called_once()


async def test_set_unsupported_chime_level_fails_before_control(
    washer: WMDevice,
) -> None:
    """Reject options absent from the model."""
    washer.set = AsyncMock()

    with pytest.raises(ValueError, match="Invalid chime volume"):
        await washer.set_buzzer_level("Very High")

    washer.set.assert_not_awaited()
