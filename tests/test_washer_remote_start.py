"""Tests for washer remote-start options and wake-up handling."""

from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.smartthinq_sensors.wideq.devices.washerDryer import (
    CourseType,
    WMDevice,
)


def test_course_info_applies_selected_option_overrides() -> None:
    """Overrides replace course defaults in the outgoing course payload."""
    device = WMDevice.__new__(WMDevice)
    device._model_info = Mock(is_info_v2=True)
    device._model_info.option_keys.return_value = []
    device._sub_key = None
    device._course_overrides = {"temp": "TEMP_60"}
    device.get_course_key = Mock(return_value=None)

    payload = device._prepare_course_info(
        {},
        "COTTON",
        {"function": [{"value": "temp", "default": "TEMP_40"}]},
        CourseType.COURSE,
        True,
        "course",
        None,
    )

    assert payload["temp"] == "TEMP_60"
    assert payload["course"] == "COTTON"


@pytest.mark.parametrize("fails", [False, True])
async def test_remote_start_scopes_and_clears_option_overrides(
    monkeypatch: pytest.MonkeyPatch, fails: bool
) -> None:
    """Overrides are available while starting and are cleared on every exit."""
    monkeypatch.setattr(WMDevice, "remote_start_enabled", property(lambda _: True))
    device = WMDevice.__new__(WMDevice)
    device._initial_bit_start = False
    device._remote_start_pressed = False
    device._course_overrides = {}
    device._get_cmd_keys = Mock(return_value=["control", "start", "key"])

    async def send_command(*args: object, **kwargs: object) -> None:
        assert device._course_overrides == {"temp": "TEMP_60"}
        if fails:
            raise RuntimeError("request failed")

    device.set = AsyncMock(side_effect=send_command)

    if fails:
        with pytest.raises(RuntimeError, match="request failed"):
            await device.remote_start(overrides={"temp": "TEMP_60"})
    else:
        await device.remote_start(overrides={"temp": "TEMP_60"})
        assert device._remote_start_pressed

    assert device._course_overrides == {}


async def test_wake_up_is_sent_when_standby_state_is_missing() -> None:
    """Wake-up remains possible when a sleeping device reports no status."""
    device = WMDevice.__new__(WMDevice)
    device._stand_by = False
    device.__dict__["_state_power_on_init"] = "STATE_INITIAL"
    device._get_cmd_keys = Mock(return_value=["control", "wake", None])
    device._update_status = Mock()
    device.set = AsyncMock()

    await device.wake_up()

    device.set.assert_awaited_once_with("control", "wake")
    assert device._stand_by is False
