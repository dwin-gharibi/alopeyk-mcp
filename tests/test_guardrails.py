"""Tests for the ordering safety guardrail.

The core promise: when ``enable_ordering`` is false (or ``read_only`` is true),
the mutation tools on BOTH services (create/cancel/finish order; create/update/
cancel parcel; loyalty buy) return a structured ``ordering_disabled`` refusal and
NEVER contact the Alopeyk API. When ordering is on, the request goes through.
Read-only tools are unaffected.
"""

from __future__ import annotations

import httpx
import pytest
import respx

from alopeyk_mcp.guardrails import (
    ORDERING_DISABLED_PAYLOAD,
    OrderingDisabledError,
    ensure_ordering_enabled,
)
from alopeyk_mcp.server import build_server

from .conftest import structured

ONDEMAND = "https://api.alopeyk.test/api/v2"
BUSINESS = "https://api.alopeyk.test/business-service/api/v1"
LOGIN = f"{BUSINESS}/login"

ONDEMAND_GATED = [
    (
        "alopeyk_create_order",
        {
            "transport_type": "motorbike",
            "addresses": [
                {"type": "origin", "lat": 35.7, "lng": 51.4},
                {"type": "destination", "lat": 35.8, "lng": 51.5},
            ],
        },
        "post",
        f"{ONDEMAND}/orders",
    ),
    (
        "alopeyk_cancel_order",
        {"order_id": 42, "comment": "changed my mind"},
        "get",
        f"{ONDEMAND}/orders/42/cancel",
    ),
    (
        "alopeyk_finish_order",
        {"order_id": 42, "rate": 5},
        "post",
        f"{ONDEMAND}/orders/42/finish",
    ),
]

ALONOMIC_GATED = [
    (
        "alonomic_create_parcel",
        {
            "drop": {"address": {"province": "Tehran", "city": "Tehran"}},
            "parcel": {"size": 3, "value": 1000, "weight": 500},
            "pickup": {
                "date": "2026-06-01",
                "date_type": "next",
                "address": {"lat": 35.7, "lng": 51.4, "address": "A"},
            },
        },
        "post",
        f"{BUSINESS}/parcels",
    ),
    (
        "alonomic_update_parcel",
        {"parcel_id": 7, "parcel": {"value": 2000}},
        "put",
        f"{BUSINESS}/parcels/7",
    ),
    (
        "alonomic_cancel_parcel",
        {"parcel_id": 7},
        "delete",
        f"{BUSINESS}/parcels/7",
    ),
]


async def _call(server, name: str, args: dict) -> dict:
    return structured(await server.call_tool(name, args))


def _mock(method: str, url: str):
    return getattr(respx, method)(url)


def test_ensure_ordering_enabled_raises_when_off() -> None:
    class _Cfg:
        def ordering_allowed(self) -> bool:
            return False

    with pytest.raises(OrderingDisabledError):
        ensure_ordering_enabled(_Cfg())


def test_ensure_ordering_enabled_passes_when_on() -> None:
    class _Cfg:
        def ordering_allowed(self) -> bool:
            return True

    ensure_ordering_enabled(_Cfg())


def test_ensure_ordering_duck_typed_flags() -> None:
    class _On:
        enable_ordering = True
        read_only = False

    class _ReadOnly:
        enable_ordering = True
        read_only = True

    ensure_ordering_enabled(_On())
    with pytest.raises(OrderingDisabledError):
        ensure_ordering_enabled(_ReadOnly())


@pytest.mark.parametrize("name,args,method,url", ONDEMAND_GATED + ALONOMIC_GATED)
@respx.mock
async def test_gated_tool_refuses_when_ordering_disabled(
    set_instance, name, args, method, url
) -> None:
    set_instance(
        "default",
        access_token="tok",
        email="a@b.c",
        password="p",
        enable_ordering=False,
        default=True,
    )
    server = build_server()
    respx.post(LOGIN).mock(return_value=httpx.Response(200, json={"token": "t"}))
    route = _mock(method, url).mock(
        return_value=httpx.Response(200, json={"data": {}})
    )

    result = await _call(server, name, args)

    assert result == ORDERING_DISABLED_PAYLOAD
    assert result["error"] == "ordering_disabled"
    assert "enable_ordering=true" in result["message"]
    assert not route.called


@pytest.mark.parametrize("name,args,method,url", ONDEMAND_GATED + ALONOMIC_GATED)
@respx.mock
async def test_gated_tool_refuses_even_without_credentials(
    set_instance, name, args, method, url
) -> None:
    set_instance("default", enable_ordering=False, default=True)
    server = build_server()
    route = _mock(method, url).mock(return_value=httpx.Response(200, json={}))

    result = await _call(server, name, args)
    assert result["error"] == "ordering_disabled"
    assert not route.called


@pytest.mark.parametrize("name,args,method,url", ONDEMAND_GATED)
@respx.mock
async def test_ondemand_gated_tool_allowed_when_ordering_enabled(
    set_instance, name, args, method, url
) -> None:
    set_instance(
        "default", access_token="tok", enable_ordering=True, default=True
    )
    server = build_server()
    route = _mock(method, url).mock(
        return_value=httpx.Response(200, json={"data": {"ok": True}})
    )

    result = await _call(server, name, args)

    assert route.called
    assert route.calls.last.request.headers["Authorization"] == "Bearer tok"
    assert result.get("data", {}).get("ok") is True


@pytest.mark.parametrize("name,args,method,url", ALONOMIC_GATED)
@respx.mock
async def test_alonomic_gated_tool_allowed_when_ordering_enabled(
    set_instance, name, args, method, url
) -> None:
    set_instance(
        "default",
        email="a@b.c",
        password="p",
        enable_ordering=True,
        default=True,
    )
    server = build_server()
    respx.post(LOGIN).mock(
        return_value=httpx.Response(200, json={"token": "biz-token"})
    )
    if method == "delete":
        route = _mock(method, url).mock(return_value=httpx.Response(204))
    else:
        route = _mock(method, url).mock(
            return_value=httpx.Response(200, json={"data": {"ok": True}})
        )

    result = await _call(server, name, args)

    assert route.called
    assert route.calls.last.request.headers["Authorization"] == "Bearer biz-token"
    assert "error" not in result

@respx.mock
async def test_read_only_tool_works_with_ordering_disabled(set_instance) -> None:
    set_instance(
        "default", access_token="tok", enable_ordering=False, default=True
    )
    server = build_server()
    route = respx.post(f"{ONDEMAND}/orders/price/calc").mock(
        return_value=httpx.Response(200, json={"price": 100})
    )
    result = await _call(
        server,
        "alopeyk_get_price",
        {
            "transport_type": "motorbike",
            "addresses": [
                {"type": "origin", "lat": 35.7, "lng": 51.4},
                {"type": "destination", "lat": 35.8, "lng": 51.5},
            ],
        },
    )
    assert route.called
    assert "error" not in result
    assert result["price"] == 100


@respx.mock
async def test_ordering_refusal_is_per_instance(set_instance) -> None:
    set_instance(
        "viewer", access_token="v", enable_ordering=False, default=True
    )
    set_instance("biz", access_token="b", enable_ordering=True)
    server = build_server()

    route = respx.post(f"{ONDEMAND}/orders").mock(
        return_value=httpx.Response(200, json={"data": {"id": 1}})
    )
    args = {
        "transport_type": "motorbike",
        "addresses": [
            {"type": "origin", "lat": 35.7, "lng": 51.4},
            {"type": "destination", "lat": 35.8, "lng": 51.5},
        ],
    }

    refused = await _call(server, "alopeyk_create_order", args)
    assert refused["error"] == "ordering_disabled"
    assert not route.called

    allowed = await _call(
        server, "alopeyk_create_order", {**args, "instance": "biz"}
    )
    assert route.called
    assert allowed["data"]["id"] == 1


@respx.mock
async def test_read_only_blocks_ordering_even_when_enabled(set_instance) -> None:
    set_instance(
        "default",
        access_token="tok",
        enable_ordering=True,
        read_only=True,
        default=True,
    )
    server = build_server()
    route = respx.post(f"{ONDEMAND}/orders").mock(
        return_value=httpx.Response(200, json={"data": {}})
    )
    result = await _call(
        server,
        "alopeyk_create_order",
        {
            "transport_type": "motorbike",
            "addresses": [
                {"type": "origin", "lat": 35.7, "lng": 51.4},
                {"type": "destination", "lat": 35.8, "lng": 51.5},
            ],
        },
    )
    assert result["error"] == "ordering_disabled"
    assert not route.called


@respx.mock
async def test_loyalty_buy_refused_when_ordering_disabled(set_instance) -> None:
    set_instance(
        "default", access_token="tok", enable_ordering=False, default=True
    )
    server = build_server()
    route = respx.post(f"{ONDEMAND}/loyalty/customer/products/5").mock(
        return_value=httpx.Response(200, json={"data": {}})
    )
    result = await _call(
        server, "alopeyk_loyalty_products", {"product_id": 5, "buy": True}
    )
    assert result["error"] == "ordering_disabled"
    assert not route.called


@respx.mock
async def test_loyalty_list_allowed_when_ordering_disabled(set_instance) -> None:
    set_instance(
        "default", access_token="tok", enable_ordering=False, default=True
    )
    server = build_server()
    route = respx.get(f"{ONDEMAND}/loyalty/customer/products").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    result = await _call(server, "alopeyk_loyalty_products", {})
    assert route.called
    assert "error" not in result
