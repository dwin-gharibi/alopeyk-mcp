"""Tests for the On-Demand misc tools (config/profile/coupon/loyalty) and the
local URL/static helpers (no network)."""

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
    set_instance("default", access_token="tok", default=True)
    return build_server()


async def _call(server, name: str, args: dict) -> dict:
    return structured(await server.call_tool(name, args))


@respx.mock
async def test_get_config(od_server) -> None:
    route = respx.get(f"{ONDEMAND}/config").mock(
        return_value=httpx.Response(200, json={"status": "ok", "version": 2})
    )
    result = await _call(od_server, "alopeyk_get_config", {})
    assert route.called
    assert result["version"] == 2


@respx.mock
async def test_get_profile_uses_columns(od_server) -> None:
    route = respx.get(f"{ONDEMAND}/show-profile").mock(
        return_value=httpx.Response(200, json={"data": {"credit": 50000}})
    )
    result = await _call(od_server, "alopeyk_get_profile", {})
    assert route.called
    sent = str(route.calls.last.request.url)
    assert "columns=" in sent and "credit" in sent
    assert result["data"]["credit"] == 50000


@respx.mock
async def test_validate_coupon(od_server) -> None:
    route = respx.post(f"{ONDEMAND}/coupons").mock(
        return_value=httpx.Response(200, json={"valid": True})
    )
    result = await _call(od_server, "alopeyk_validate_coupon", {"code": "SAVE10"})
    assert route.called
    body = json.loads(route.calls.last.request.content.decode())
    assert body == {"code": "SAVE10"}
    assert result["valid"] is True


@respx.mock
async def test_loyalty_products_list(od_server) -> None:
    route = respx.get(f"{ONDEMAND}/loyalty/customer/products").mock(
        return_value=httpx.Response(200, json={"data": [{"id": 1}]})
    )
    result = await _call(od_server, "alopeyk_loyalty_products", {})
    assert route.called
    assert result["data"][0]["id"] == 1


@respx.mock
async def test_loyalty_products_list_by_id(od_server) -> None:
    route = respx.get(f"{ONDEMAND}/loyalty/customer/products/9").mock(
        return_value=httpx.Response(200, json={"data": {"id": 9}})
    )
    result = await _call(od_server, "alopeyk_loyalty_products", {"product_id": 9})
    assert route.called
    assert result["data"]["id"] == 9


@respx.mock
async def test_loyalty_buy_with_id(set_instance) -> None:
    set_instance("default", access_token="tok", enable_ordering=True, default=True)
    server = build_server()
    route = respx.post(f"{ONDEMAND}/loyalty/customer/products/9").mock(
        return_value=httpx.Response(200, json={"data": {"bought": True}})
    )
    result = await _call(
        server, "alopeyk_loyalty_products", {"product_id": 9, "buy": True}
    )
    assert route.called
    assert result["data"]["bought"] is True


@respx.mock
async def test_loyalty_buy_without_id_is_validation_error(set_instance) -> None:
    set_instance("default", access_token="tok", enable_ordering=True, default=True)
    server = build_server()
    route = respx.post(f"{ONDEMAND}/loyalty/customer/products").mock(
        return_value=httpx.Response(200, json={})
    )
    result = await _call(server, "alopeyk_loyalty_products", {"buy": True})
    assert result["error_type"] == "validation_error"
    assert not route.called


async def test_tracking_url(od_server) -> None:
    result = await _call(
        od_server, "alopeyk_tracking_url", {"order_token": "TKN123"}
    )
    assert result["tracking_url"] == "https://tracking.alopeyk.test/#/TKN123"
    assert result["order_token"] == "TKN123"


async def test_tracking_url_validates_token(od_server) -> None:
    result = await _call(od_server, "alopeyk_tracking_url", {"order_token": ""})
    assert result["error_type"] == "validation_error"


async def test_print_invoice_url(od_server) -> None:
    result = await _call(
        od_server,
        "alopeyk_print_invoice_url",
        {"order_id": 42, "order_token": "TKN"},
    )
    assert "orders/42/invoice" in result["invoice_url"]
    assert "token=TKN" in result["invoice_url"]
    assert result["order_id"] == 42


async def test_payment_route_default_gateway(od_server) -> None:
    result = await _call(
        od_server, "alopeyk_payment_route", {"user_id": 5, "amount": 100000}
    )
    assert result["gateway"] == "saman"
    assert "user_id=5" in result["payment_url"]
    assert "amount=100000" in result["payment_url"]


async def test_payment_route_zarinpal(od_server) -> None:
    result = await _call(
        od_server,
        "alopeyk_payment_route",
        {"user_id": 5, "amount": 50000, "gateway": "zarinpal"},
    )
    assert result["gateway"] == "zarinpal"
    assert "/payments/zarinpal" in result["payment_url"]


async def test_payment_route_bad_gateway(od_server) -> None:
    result = await _call(
        od_server,
        "alopeyk_payment_route",
        {"user_id": 5, "amount": 50000, "gateway": "paypal"},
    )
    assert result["error_type"] == "validation_error"


async def test_payment_route_rejects_zero_amount(od_server) -> None:
    result = await _call(
        od_server, "alopeyk_payment_route", {"user_id": 5, "amount": 0}
    )
    assert result["error_type"] == "validation_error"


async def test_transport_types(od_server) -> None:
    result = await _call(od_server, "alopeyk_transport_types", {})
    assert "motorbike" in result["transport_types"]
    assert "cargo_s" in result["transport_types"]
    assert len(result["transport_types"]) == 5


async def test_cities(od_server) -> None:
    result = await _call(od_server, "alopeyk_cities", {})
    assert "tehran" in result["cities"]
    assert "mashhad" in result["cities"]
    assert len(result["cities"]) == 8


async def test_static_helpers_work_without_credentials(set_instance) -> None:
    server = build_server()
    result = await _call(server, "alopeyk_transport_types", {})
    assert "motorbike" in result["transport_types"]
    tr = await _call(server, "alopeyk_tracking_url", {"order_token": "X"})
    assert tr["tracking_url"] == "https://tracking.alopeyk.com/#/X"
