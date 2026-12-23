"""Tests for integration setup and device-registry compatibility."""

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_CLIENT_ID, CONF_REGION, CONF_TOKEN, Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from custom_components.smartthinq_sensors import AUTH_RETRY, async_get_lg_device
from custom_components.smartthinq_sensors.const import (
    CONF_LANGUAGE,
    CONF_SCAN_INTERVAL,
    CONF_USE_API_V2,
    DOMAIN,
)
from custom_components.smartthinq_sensors.wideq.core_exceptions import (
    InvalidCredentialError,
    TokenError,
    UseOfficialAPIError,
)


async def test_async_get_lg_device_finds_registered_device(hass):
    """Find a registered device by its LG id, scoped to its config entry."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)

    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "test-lg-device-id")},
        name="Test LG Device",
    )

    found = async_get_lg_device(device_registry, "test-lg-device-id", entry.entry_id)

    assert found is not None
    assert found.name == "Test LG Device"


async def test_async_get_lg_device_returns_none_for_unknown_device(hass):
    """No device registered under an unknown LG device id returns None."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)

    device_registry = dr.async_get(hass)

    found = async_get_lg_device(device_registry, "does-not-exist", entry.entry_id)

    assert found is None


def test_async_get_lg_device_scoped_to_config_entry_via_new_api():
    """Pass through the new API's config-entry-scoped result."""

    class _FakeRegistryWithNewApi:
        def async_get_device_by_identifier(self, identifier, config_entry_id):
            if config_entry_id == "entry-a":
                return "device-on-entry-a"
            return None

    registry = _FakeRegistryWithNewApi()

    assert async_get_lg_device(registry, "shared-id", "entry-a") == "device-on-entry-a"
    assert async_get_lg_device(registry, "shared-id", "entry-b") is None


async def test_async_get_lg_device_scoped_to_config_entry_fallback_does_not_scope(
    hass,
):
    """Document that the deprecated fallback looks up by identifier alone."""
    entry_a = MockConfigEntry(domain=DOMAIN)
    entry_a.add_to_hass(hass)
    entry_b = MockConfigEntry(domain=DOMAIN)
    entry_b.add_to_hass(hass)

    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry_a.entry_id,
        identifiers={(DOMAIN, "shared-id")},
        name="Device on entry A",
    )

    found_on_a = async_get_lg_device(device_registry, "shared-id", entry_a.entry_id)
    found_on_b = async_get_lg_device(device_registry, "shared-id", entry_b.entry_id)

    assert found_on_a is not None
    if hasattr(type(device_registry), "async_get_device_by_identifier"):
        assert found_on_b is None
    else:
        assert found_on_b is found_on_a


def test_async_get_lg_device_falls_back_without_new_api(hass, monkeypatch):
    """Use deprecated async_get_device when the new API is unavailable."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)

    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "fallback-device-id")},
        name="Fallback Device",
    )

    monkeypatch.delattr(
        type(device_registry), "async_get_device_by_identifier", raising=False
    )

    found = async_get_lg_device(device_registry, "fallback-device-id", entry.entry_id)

    assert found is not None
    assert found.name == "Fallback Device"


def test_async_get_lg_device_uses_new_api_when_available(monkeypatch):
    """Prefer async_get_device_by_identifier when the registry supports it."""
    calls = []

    class _FakeRegistryWithNewApi:
        def async_get_device_by_identifier(self, identifier, config_entry_id):
            calls.append((identifier, config_entry_id))
            return "sentinel-device"

        def async_get_device(self, identifiers):
            raise AssertionError(
                "async_get_lg_device must prefer async_get_device_by_identifier "
                "when it exists, not fall back to the deprecated method"
            )

    result = async_get_lg_device(
        _FakeRegistryWithNewApi(), "some-device-id", "some-entry-id"
    )

    assert result == "sentinel-device"
    assert calls == [((DOMAIN, "some-device-id"), "some-entry-id")]


@pytest.fixture
def entry(hass):
    """Create an entry without contacting LG."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_REGION: "US",
            CONF_LANGUAGE: "en-US",
            CONF_USE_API_V2: True,
            CONF_TOKEN: "test-token",
            CONF_CLIENT_ID: "test-client",
        },
        options={CONF_SCAN_INTERVAL: 120},
    )
    entry.add_to_hass(hass)
    return entry


@pytest.mark.parametrize(
    "failure",
    ["client", "client_repeated", "auth", "token", "devices", "empty_discovery"],
)
async def test_setup_retry_then_recovery(hass, entry, failure, freezer):
    """Retry through HA, set up the real number platform once, and unload it."""
    client = AsyncMock()
    client.has_devices = True
    create = AsyncMock(return_value=client)
    discover = AsyncMock(return_value=({}, {}, {}))
    if failure == "client_repeated":
        create.side_effect = [
            UseOfficialAPIError("temporary rejection"),
            UseOfficialAPIError("still unavailable"),
            client,
        ]
    elif failure == "client":
        create.side_effect = [UseOfficialAPIError("temporary rejection"), client]
    elif failure == "auth":
        create.side_effect = [InvalidCredentialError("temporary rejection"), client]
    elif failure == "token":
        create.side_effect = [TokenError(), client]
    elif failure == "devices":
        discover.side_effect = [
            UseOfficialAPIError("temporary rejection"),
            ({}, {}, {}),
        ]
    else:
        discover.side_effect = [({}, {}, None), ({}, {}, {})]

    with (
        patch(
            "custom_components.smartthinq_sensors.LGEAuthentication.create_client_from_token",
            create,
        ),
        patch("custom_components.smartthinq_sensors.lge_devices_setup", discover),
        patch(
            "custom_components.smartthinq_sensors.SMARTTHINQ_PLATFORMS",
            [Platform.NUMBER],
        ),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert entry.state is ConfigEntryState.SETUP_RETRY
        if failure == "token":
            assert hass.data[DOMAIN][AUTH_RETRY] == 1
        assert hass.states.get("number.scan_interval") is None
        if failure in ("devices", "empty_discovery"):
            client.close.assert_awaited_once()
        else:
            client.close.assert_not_awaited()

        if failure == "client_repeated":
            freezer.tick(timedelta(seconds=60))
            async_fire_time_changed(hass, dt_util.utcnow())
            await hass.async_block_till_done(wait_background_tasks=True)
            assert entry.state is ConfigEntryState.SETUP_RETRY
            assert hass.states.get("number.scan_interval") is None

        freezer.tick(timedelta(seconds=60))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)
        assert entry.state is ConfigEntryState.LOADED
        state = hass.states.get("number.scan_interval")
        assert state is not None
        assert float(state.state) == 120
        assert AUTH_RETRY not in hass.data[DOMAIN]
        assert create.await_count == (3 if failure == "client_repeated" else 2)

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        state = hass.states.get("number.scan_interval")
        assert state is not None
        assert state.state == "unavailable"
        assert state.attributes["restored"]
        assert client.close.await_count == (
            2 if failure in ("devices", "empty_discovery") else 1
        )


async def test_unload_cancels_setup_retry(hass, entry):
    """Unloading an entry waiting for LG cancels Home Assistant's retry."""
    create = AsyncMock(side_effect=UseOfficialAPIError("temporary rejection"))
    with patch(
        "custom_components.smartthinq_sensors.LGEAuthentication.create_client_from_token",
        create,
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.SETUP_RETRY
        assert await hass.config_entries.async_unload(entry.entry_id)
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=10))
        await hass.async_block_till_done(wait_background_tasks=True)
        create.assert_awaited_once()
