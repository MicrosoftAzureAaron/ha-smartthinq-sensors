"""Tests for ThinQ API response and password-login handling."""

from unittest.mock import patch

import pytest

from custom_components.smartthinq_sensors.wideq import core_exceptions as exc
from custom_components.smartthinq_sensors.wideq.core_async import CoreAsync


class _FakeResponse:
    def __init__(self, *, json_data=None, text_data="", status=200):
        self._json_data = json_data
        self._text_data = text_data
        self.status = status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def json(self):
        return self._json_data

    async def text(self):
        return self._text_data


class _FakeSession:
    def __init__(self, responses):
        self._responses = iter(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        return next(self._responses)

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        return next(self._responses)


@pytest.mark.parametrize("is_api_v2", [False, True])
async def test_manage_lge_result_rejects_non_object_response(is_api_v2):
    """Null JSON responses use the integration's invalid-response error path."""
    core = CoreAsync()

    with pytest.raises(exc.InvalidResponseError):
        core._manage_lge_result(None, is_api_v2)


def _login_responses(signature_response):
    """Return queued responses for a successful login exchange."""
    account = {
        "userIDType": "EMAIL",
        "country": "US",
        "userID": "user@example.test",
        "loginSessionID": "session",
    }
    return [
        _FakeResponse(
            json_data={
                "signature": "pre-login-signature",
                "tStamp": "timestamp",
                "encrypted_pw": "encrypted-password",
            }
        ),
        _FakeResponse(json_data={"account": account}),
        signature_response,
        _FakeResponse(json_data={"status": 1}),
    ]


async def test_auth_user_login_uses_server_signature_endpoint():
    """The EMP exchange accepts LG's plain-text spx/signature response."""
    session = _FakeSession(
        _login_responses(_FakeResponse(text_data="server-signature"))
    )
    core = CoreAsync("US", "en-US", session=session)

    with patch.object(core, "_oauth2_signature") as local_signature:
        result = await core.auth_user_login(
            "https://login.example/spx/",
            "https://emp.example/",
            "user@example.test",
            "encrypted-password",
        )

    assert result == {"status": 1}
    assert [call[0] for call in session.calls] == ["POST", "POST", "GET", "POST"]
    signature_url = session.calls[2][1]
    assert signature_url.startswith("https://login.example/spx/signature?")
    assert session.calls[-1][2]["headers"]["lgemp-x-signature"] == "server-signature"
    local_signature.assert_not_called()


async def test_auth_user_login_falls_back_to_search_key():
    """The removed endpoint remains a fallback when spx/signature is unavailable."""
    session = _FakeSession(
        [
            *_login_responses(
                _FakeResponse(text_data="<html>missing</html>", status=404)
            )[:3],
            _FakeResponse(text_data='{"returnData":"legacy-secret"}'),
            _FakeResponse(json_data={"status": 1}),
        ]
    )
    core = CoreAsync("US", "en-US", session=session)

    with patch.object(core, "_oauth2_signature", return_value="legacy-signature"):
        result = await core.auth_user_login(
            "https://login.example/spx/",
            "https://emp.example/",
            "user@example.test",
            "encrypted-password",
        )

    assert result == {"status": 1}
    assert [call[0] for call in session.calls] == [
        "POST",
        "POST",
        "GET",
        "GET",
        "POST",
    ]
    assert "searchKey?" in session.calls[3][1]
    assert session.calls[-1][2]["headers"]["lgemp-x-signature"] == "legacy-signature"
