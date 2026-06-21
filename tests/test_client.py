"""Tests for the async AlopeykClient: base routing, On-Demand Bearer auth, the
Alonomic email/password login flow (token cache + 401 re-login), the
X-Requested-With header, and secret redaction.
"""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from alopeyk_mcp.client import (
    ALONOMIC,
    ONDEMAND,
    AlopeykClient,
    AlopeykError,
    _clear_token_cache,
)
from alopeyk_mcp.config import InstanceConfig

ONDEMAND_BASE = "https://api.alopeyk.test/api/v2"
BUSINESS_BASE = "https://api.alopeyk.test/business-service/api/v1"
LOGIN = f"{BUSINESS_BASE}/login"


@pytest.fixture(autouse=True)
def _reset_token_cache():
    """Clear the in-memory Alonomic login-token cache around every client test."""
    _clear_token_cache()
    yield
    _clear_token_cache()


def _config(
    access_token: str | None = "tok",
    *,
    email: str | None = None,
    password: str | None = None,
    alonomic_token: str | None = None,
) -> InstanceConfig:
    return InstanceConfig(
        ondemand_base_url=ONDEMAND_BASE + "/",
        business_base_url=BUSINESS_BASE + "/",
        access_token=access_token,
        email=email,
        password=password,
        alonomic_token=alonomic_token,
    )


def _login_config(**overrides) -> InstanceConfig:
    """An Alonomic email/password instance (no pre-issued token)."""
    base = {
        "ondemand_base_url": ONDEMAND_BASE + "/",
        "business_base_url": BUSINESS_BASE + "/",
        "access_token": None,
        "email": "ops@example.com",
        "password": "secret",
    }
    base.update(overrides)
    return InstanceConfig(**base)


@respx.mock
async def test_ondemand_get_uses_ondemand_base() -> None:
    route = respx.get(f"{ONDEMAND_BASE}/config").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )
    async with AlopeykClient(_config()) as client:
        result = await client.get_json("config", service=ONDEMAND)
    assert result == {"status": "ok"}
    assert route.called


@respx.mock
async def test_alonomic_get_uses_business_base() -> None:
    respx.post(LOGIN).mock(
        return_value=httpx.Response(200, json={"token": "tk"})
    )
    route = respx.get(f"{BUSINESS_BASE}/me").mock(
        return_value=httpx.Response(200, json={"id": 1})
    )
    async with AlopeykClient(_login_config()) as client:
        result = await client.get_json("me", service=ALONOMIC)
    assert result == {"id": 1}
    assert route.called


@respx.mock
async def test_x_requested_with_header_always_sent() -> None:
    route = respx.get(f"{ONDEMAND_BASE}/config").mock(
        return_value=httpx.Response(200, json={})
    )
    async with AlopeykClient(_config()) as client:
        await client.get_json("config", service=ONDEMAND)
    headers = route.calls.last.request.headers
    assert headers["X-Requested-With"] == "XMLHttpRequest"
    assert "application/json" in headers["Content-Type"]


@respx.mock
async def test_ondemand_sends_bearer_access_token() -> None:
    route = respx.get(f"{ONDEMAND_BASE}/config").mock(
        return_value=httpx.Response(200, json={})
    )
    async with AlopeykClient(_config("my-jwt")) as client:
        await client.get_json("config", service=ONDEMAND)
    assert route.calls.last.request.headers["Authorization"] == "Bearer my-jwt"


async def test_ondemand_without_token_raises() -> None:
    async with AlopeykClient(_config(None)) as client:
        with pytest.raises(AlopeykError) as excinfo:
            await client.get_json("config", service=ONDEMAND)
    assert "access_token" in str(excinfo.value)


@respx.mock
async def test_ondemand_post_sends_body() -> None:
    route = respx.post(f"{ONDEMAND_BASE}/orders/price/calc").mock(
        return_value=httpx.Response(200, json={"price": 100})
    )
    async with AlopeykClient(_config("tkn")) as client:
        await client.post_json(
            "orders/price/calc", service=ONDEMAND, json={"transport_type": "car"}
        )
    body = json.loads(route.calls.last.request.content.decode())
    assert body == {"transport_type": "car"}
    assert route.calls.last.request.headers["Authorization"] == "Bearer tkn"


@respx.mock
async def test_alonomic_login_then_call_uses_token() -> None:
    login = respx.post(LOGIN).mock(
        return_value=httpx.Response(200, json={"token": "issued-123"})
    )
    me = respx.get(f"{BUSINESS_BASE}/me").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )
    async with AlopeykClient(_login_config()) as client:
        result = await client.get_json("me", service=ALONOMIC)
    assert result == {"ok": True}
    assert login.called
    body = json.loads(login.calls.last.request.content.decode())
    assert body == {"email": "ops@example.com", "password": "secret"}
    assert me.calls.last.request.headers["Authorization"] == "Bearer issued-123"


@respx.mock
async def test_alonomic_login_token_under_data() -> None:
    respx.post(LOGIN).mock(
        return_value=httpx.Response(200, json={"data": {"token": "nested-tok"}})
    )
    me = respx.get(f"{BUSINESS_BASE}/me").mock(
        return_value=httpx.Response(200, json={})
    )
    async with AlopeykClient(_login_config()) as client:
        await client.get_json("me", service=ALONOMIC)
    assert me.calls.last.request.headers["Authorization"] == "Bearer nested-tok"


@respx.mock
async def test_alonomic_login_cached_across_calls() -> None:
    login = respx.post(LOGIN).mock(
        return_value=httpx.Response(200, json={"token": "cached"})
    )
    respx.get(f"{BUSINESS_BASE}/me").mock(
        return_value=httpx.Response(200, json={})
    )
    async with AlopeykClient(_login_config()) as client:
        await client.get_json("me", service=ALONOMIC)
        await client.get_json("me", service=ALONOMIC)
    assert login.call_count == 1


@respx.mock
async def test_alonomic_login_cache_keyed_by_password() -> None:
    tokens = iter(["tok-for-p1", "tok-for-p2"])
    login = respx.post(LOGIN).mock(
        side_effect=lambda request: httpx.Response(
            200, json={"token": next(tokens)}
        )
    )
    me = respx.get(f"{BUSINESS_BASE}/me").mock(
        return_value=httpx.Response(200, json={})
    )
    async with AlopeykClient(_login_config(password="P1")) as c1:
        await c1.get_json("me", service=ALONOMIC)
    async with AlopeykClient(_login_config(password="P2")) as c2:
        await c2.get_json("me", service=ALONOMIC)
    assert login.call_count == 2
    assert me.calls.last.request.headers["Authorization"] == "Bearer tok-for-p2"


@respx.mock
async def test_alonomic_reauth_on_401() -> None:
    tokens = iter(["first", "second"])
    login = respx.post(LOGIN).mock(
        side_effect=lambda request: httpx.Response(
            200, json={"token": next(tokens)}
        )
    )
    responses = iter(
        [
            httpx.Response(401, json={"error": "expired"}),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    me = respx.get(f"{BUSINESS_BASE}/me").mock(
        side_effect=lambda request: next(responses)
    )
    async with AlopeykClient(_login_config()) as client:
        result = await client.get_json("me", service=ALONOMIC)
    assert result == {"ok": True}
    assert login.call_count == 2
    assert me.calls.last.request.headers["Authorization"] == "Bearer second"


@respx.mock
async def test_alonomic_pre_issued_token_skips_login() -> None:
    me = respx.get(f"{BUSINESS_BASE}/me").mock(
        return_value=httpx.Response(200, json={})
    )
    cfg = _config(None, alonomic_token="preset")
    async with AlopeykClient(cfg) as client:
        await client.get_json("me", service=ALONOMIC)
    assert me.calls.last.request.headers["Authorization"] == "Bearer preset"


@respx.mock
async def test_alonomic_login_missing_token_raises() -> None:
    respx.post(LOGIN).mock(
        return_value=httpx.Response(200, json={"data": {}})
    )
    async with AlopeykClient(_login_config()) as client:
        with pytest.raises(AlopeykError) as excinfo:
            await client.get_json("me", service=ALONOMIC)
    assert "token" in str(excinfo.value).lower()


async def test_alonomic_without_credentials_raises() -> None:
    async with AlopeykClient(_config(None)) as client:
        with pytest.raises(AlopeykError) as excinfo:
            await client.get_json("me", service=ALONOMIC)
    assert "Alonomic" in str(excinfo.value)


@respx.mock
async def test_login_reports_success() -> None:
    respx.post(LOGIN).mock(
        return_value=httpx.Response(200, json={"token": "abc"})
    )
    async with AlopeykClient(_login_config()) as client:
        assert await client.login() is True


async def test_login_without_credentials_raises() -> None:
    async with AlopeykClient(_config(None)) as client:
        with pytest.raises(AlopeykError):
            await client.login()


@respx.mock
async def test_put_and_delete_route_to_alonomic() -> None:
    respx.post(LOGIN).mock(return_value=httpx.Response(200, json={"token": "t"}))
    put = respx.put(f"{BUSINESS_BASE}/parcels/5").mock(
        return_value=httpx.Response(200, json={"updated": True})
    )
    delete = respx.delete(f"{BUSINESS_BASE}/parcels/5").mock(
        return_value=httpx.Response(204)
    )
    async with AlopeykClient(_login_config()) as client:
        updated = await client.put_json(
            "parcels/5", service=ALONOMIC, json={"x": 1}
        )
        deleted = await client.delete_json("parcels/5", service=ALONOMIC)
    assert updated == {"updated": True}
    assert deleted is None
    assert put.called and delete.called


@respx.mock
async def test_non_2xx_raises_with_status_and_payload() -> None:
    respx.post(f"{ONDEMAND_BASE}/orders").mock(
        return_value=httpx.Response(422, json={"error": "bad addresses"})
    )
    async with AlopeykClient(_config()) as client:
        with pytest.raises(AlopeykError) as excinfo:
            await client.post_json("orders", service=ONDEMAND, json={})
    assert excinfo.value.status_code == 422
    assert excinfo.value.payload == {"error": "bad addresses"}


@respx.mock
async def test_error_message_redacts_bearer_token() -> None:
    respx.get(f"{ONDEMAND_BASE}/config").mock(
        return_value=httpx.Response(
            401, json={"detail": "Bearer abc123secret rejected"}
        )
    )
    async with AlopeykClient(_config()) as client:
        with pytest.raises(AlopeykError) as excinfo:
            await client.get_json("config", service=ONDEMAND)
    assert "abc123secret" not in str(excinfo.value)
    assert "REDACTED" in str(excinfo.value)


@respx.mock
async def test_login_error_redacts_password() -> None:
    respx.post(LOGIN).mock(
        return_value=httpx.Response(
            403, json={"error": "password=SUPERSECRET rejected"}
        )
    )
    async with AlopeykClient(_login_config()) as client:
        with pytest.raises(AlopeykError) as excinfo:
            await client.get_json("me", service=ALONOMIC)
    text = str(excinfo.value)
    assert "SUPERSECRET" not in text
    assert "REDACTED" in text


@respx.mock
async def test_transport_error_wrapped_and_redacted() -> None:
    respx.get(f"{ONDEMAND_BASE}/config").mock(
        side_effect=httpx.ConnectError("boom")
    )
    async with AlopeykClient(_config()) as client:
        with pytest.raises(AlopeykError) as excinfo:
            await client.get_json("config", service=ONDEMAND)
    assert "Alopeyk" in str(excinfo.value)


@respx.mock
async def test_empty_body_returns_none() -> None:
    respx.post(f"{ONDEMAND_BASE}/orders/1/finish").mock(
        return_value=httpx.Response(204)
    )
    async with AlopeykClient(_config()) as client:
        result = await client.post_json("orders/1/finish", service=ONDEMAND)
    assert result is None


@respx.mock
async def test_base_url_trailing_slash_handled() -> None:
    cfg = InstanceConfig(
        ondemand_base_url=f"{ONDEMAND_BASE}/",
        business_base_url=f"{BUSINESS_BASE}/",
        access_token="t",
    )
    route = respx.get(f"{ONDEMAND_BASE}/config").mock(
        return_value=httpx.Response(200, json={})
    )
    async with AlopeykClient(cfg) as client:
        await client.get_json("config", service=ONDEMAND)
    assert route.called


@respx.mock
async def test_params_are_sent() -> None:
    route = respx.get(f"{ONDEMAND_BASE}/locations").mock(
        return_value=httpx.Response(200, json={})
    )
    async with AlopeykClient(_config()) as client:
        await client.get_json(
            "locations", service=ONDEMAND, params={"latlng": "35.7,51.4"}
        )
    sent = str(route.calls.last.request.url)
    assert "latlng=35.7" in sent


@respx.mock
async def test_has_token_properties() -> None:
    async with AlopeykClient(_config("x")) as client:
        assert client.has_ondemand_token is True
        assert client.has_alonomic_token is False
    async with AlopeykClient(_login_config()) as client:
        assert client.has_ondemand_token is False
        assert client.has_alonomic_token is True
        assert client.alonomic_auth_method == "login"
    async with AlopeykClient(_config(None, alonomic_token="t")) as client:
        assert client.alonomic_auth_method == "alonomic_token"
