"""Tests for the On-Demand order tools (mocked /api/v2/orders).

The ordering guardrail itself is covered in test_guardrails.py; here we use an
ordering-ENABLED instance to verify the happy paths and request shapes, plus the
always-available read-only alopeyk_get_order.
"""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from alopeyk_mcp.server import build_server

from .conftest import structured

ONDEMAND = "https://api.alopeyk.test/api/v2"
ORDERS = f"{ONDEMAND}/orders"

ADDRESSES = [
    {"type": "origin", "lat": 35.7, "lng": 51.4},
    {"type": "destination", "lat": 35.8, "lng": 51.5},
]


@pytest.fixture
def ordering_server(set_instance):
    """Server whose default instance has a token AND ordering enabled."""
    set_instance("default", access_token="tok", enable_ordering=True, default=True)
    return build_server()


async def _call(server, name: str, args: dict) -> dict:
    return structured(await server.call_tool(name, args))


def _body(route) -> dict:
    return json.loads(route.calls.last.request.content.decode())


@respx.mock
async def test_create_order_ok(ordering_server) -> None:
    route = respx.post(ORDERS).mock(
        return_value=httpx.Response(200, json={"data": {"id": 7, "token": "abc"}})
    )
    result = await _call(
        ordering_server,
        "alopeyk_create_order",
        {
            "transport_type": "motorbike",
            "addresses": ADDRESSES,
            "has_return": False,
            "cashed": True,
            "discount_coupon": "WELCOME",
        },
    )
    assert route.called
    body = _body(route)
    assert body["transport_type"] == "motorbike"
    assert body["cashed"] is True
    assert body["discount_coupon"] == "WELCOME"
    assert "scheduled_at" not in body
    assert result["data"]["id"] == 7


@respx.mock
async def test_create_order_with_schedule(ordering_server) -> None:
    route = respx.post(ORDERS).mock(
        return_value=httpx.Response(200, json={"data": {"id": 8}})
    )
    await _call(
        ordering_server,
        "alopeyk_create_order",
        {
            "transport_type": "cargo",
            "addresses": ADDRESSES,
            "scheduled_at": "2026-06-01T10:00:00Z",
        },
    )
    body = _body(route)
    assert body["scheduled_at"] == "2026-06-01T10:00:00Z"


@respx.mock
async def test_create_order_validates_addresses(ordering_server) -> None:
    route = respx.post(ORDERS).mock(return_value=httpx.Response(200, json={}))
    result = await _call(
        ordering_server,
        "alopeyk_create_order",
        {"transport_type": "car", "addresses": [{"lat": 1, "lng": 2}]},
    )
    assert result["error_type"] == "validation_error"
    assert not route.called


@respx.mock
async def test_get_order_uses_rich_columns(ordering_server) -> None:
    route = respx.get(f"{ORDERS}/42").mock(
        return_value=httpx.Response(200, json={"data": {"id": 42}})
    )
    result = await _call(ordering_server, "alopeyk_get_order", {"order_id": 42})
    assert route.called
    sent = str(route.calls.last.request.url)
    assert "columns=" in sent
    assert "courier_info" in sent
    assert "eta_minimal" in sent
    assert result["data"]["id"] == 42


@respx.mock
async def test_get_order_works_read_only(set_instance) -> None:
    set_instance("default", access_token="tok", enable_ordering=False, default=True)
    server = build_server()
    route = respx.get(f"{ORDERS}/1").mock(
        return_value=httpx.Response(200, json={"data": {"id": 1}})
    )
    result = await _call(server, "alopeyk_get_order", {"order_id": 1})
    assert route.called
    assert result["data"]["id"] == 1


@respx.mock
async def test_cancel_order_sends_comment(ordering_server) -> None:
    route = respx.get(f"{ORDERS}/42/cancel").mock(
        return_value=httpx.Response(200, json={"data": {"cancelled": True}})
    )
    result = await _call(
        ordering_server,
        "alopeyk_cancel_order",
        {"order_id": 42, "comment": "no longer needed"},
    )
    assert route.called
    sent = str(route.calls.last.request.url)
    assert "comment=" in sent
    assert result["data"]["cancelled"] is True


@respx.mock
async def test_cancel_order_requires_comment(ordering_server) -> None:
    route = respx.get(f"{ORDERS}/42/cancel").mock(
        return_value=httpx.Response(200, json={})
    )
    result = await _call(
        ordering_server,
        "alopeyk_cancel_order",
        {"order_id": 42, "comment": ""},
    )
    assert result["error_type"] == "validation_error"
    assert not route.called


@respx.mock
async def test_finish_order_body(ordering_server) -> None:
    route = respx.post(f"{ORDERS}/42/finish").mock(
        return_value=httpx.Response(200, json={"data": {"finished": True}})
    )
    await _call(
        ordering_server,
        "alopeyk_finish_order",
        {"order_id": 42, "comment": "great", "rate": 5},
    )
    body = _body(route)
    assert body == {"comment": "great", "rate": 5}


@respx.mock
async def test_finish_order_empty_body_ok(ordering_server) -> None:
    route = respx.post(f"{ORDERS}/42/finish").mock(
        return_value=httpx.Response(200, json={"data": {}})
    )
    await _call(ordering_server, "alopeyk_finish_order", {"order_id": 42})
    body = _body(route)
    assert body == {}
