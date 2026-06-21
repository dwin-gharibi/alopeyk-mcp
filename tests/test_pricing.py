"""Tests for the On-Demand pricing tools (mocked, read-only — not gated)."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from alopeyk_mcp.server import build_server

from .conftest import structured

ONDEMAND = "https://api.alopeyk.test/api/v2"


@pytest.fixture
def od_server(set_instance):
    set_instance("default", access_token="tok", enable_ordering=False, default=True)
    return build_server()


async def _call(server, name: str, args: dict) -> dict:
    return structured(await server.call_tool(name, args))


def _body(route) -> dict:
    return json.loads(route.calls.last.request.content.decode())


ADDRESSES = [
    {"type": "origin", "lat": 35.7, "lng": 51.4},
    {"type": "destination", "lat": 35.8, "lng": 51.5},
]


@respx.mock
async def test_get_price_posts_body(od_server) -> None:
    route = respx.post(f"{ONDEMAND}/orders/price/calc").mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "ok",
                "price": 85000,
                "distance": 4200,
                "duration": 900,
                "user_credit": 100000,
                "price_with_return": 150000,
            },
        )
    )
    result = await _call(
        od_server,
        "alopeyk_get_price",
        {
            "transport_type": "motorbike",
            "addresses": ADDRESSES,
            "has_return": True,
            "cashed": False,
        },
    )
    assert route.called
    body = _body(route)
    assert body["transport_type"] == "motorbike"
    assert body["has_return"] is True
    assert body["cashed"] is False
    assert body["optimize"] is False
    assert len(body["addresses"]) == 2
    assert body["addresses"][0]["type"] == "origin"
    assert result["price"] == 85000
    assert result["price_with_return"] == 150000


@respx.mock
async def test_get_price_bad_transport_still_sent_as_string(od_server) -> None:
    route = respx.post(f"{ONDEMAND}/orders/price/calc").mock(
        return_value=httpx.Response(200, json={"price": 1})
    )
    result = await _call(
        od_server,
        "alopeyk_get_price",
        {"transport_type": "Spaceship", "addresses": ADDRESSES},
    )
    assert route.called
    assert _body(route)["transport_type"] == "spaceship"
    assert "error" not in result


@respx.mock
async def test_get_price_validates_addresses(od_server) -> None:
    route = respx.post(f"{ONDEMAND}/orders/price/calc").mock(
        return_value=httpx.Response(200, json={})
    )
    result = await _call(
        od_server,
        "alopeyk_get_price",
        {"transport_type": "car", "addresses": [{"lat": 35.7, "lng": 51.4}]},
    )
    assert result["error_type"] == "validation_error"
    assert not route.called


@respx.mock
async def test_get_batch_price(od_server) -> None:
    route = respx.post(f"{ONDEMAND}/orders/batch-price").mock(
        return_value=httpx.Response(200, json={"data": [{"price": 1}, {"price": 2}]})
    )
    orders = [
        {"transport_type": "motorbike", "addresses": ADDRESSES},
        {"transport_type": "cargo", "addresses": ADDRESSES},
    ]
    result = await _call(od_server, "alopeyk_get_batch_price", {"orders": orders})
    assert route.called
    body = _body(route)
    assert body == {"orders": orders}
    assert "data" in result


@respx.mock
async def test_get_batch_price_rejects_too_many(od_server) -> None:
    route = respx.post(f"{ONDEMAND}/orders/batch-price").mock(
        return_value=httpx.Response(200, json={})
    )
    result = await _call(
        od_server, "alopeyk_get_batch_price", {"orders": [{"x": 1}] * 16}
    )
    assert result["error_type"] == "validation_error"
    assert not route.called
