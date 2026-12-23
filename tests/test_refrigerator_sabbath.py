"""Tests for refrigerator Sabbath-mode state."""

from unittest.mock import Mock

from custom_components.smartthinq_sensors.wideq.device_info import (
    DeviceInfo,
    DeviceType,
)
from custom_components.smartthinq_sensors.wideq.devices.refrigerator import (
    RefrigeratorDevice,
    RefrigeratorStatus,
)


def test_sabbath_state_is_refreshed_from_each_poll() -> None:
    """Do not retain a stale Sabbath value across status updates."""
    device = RefrigeratorDevice(
        Mock(),
        DeviceInfo({"deviceId": "test-fridge", "deviceType": DeviceType.REFRIGERATOR}),
    )
    status = RefrigeratorStatus(device, {})
    status.lookup_enum = Mock(side_effect=["SABBATH_ON", "SABBATH_OFF"])

    assert status._get_sabbath_state() == "SABBATH_ON"
    assert status._get_sabbath_state() == "SABBATH_OFF"
    assert status.lookup_enum.call_count == 2
