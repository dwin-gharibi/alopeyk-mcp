"""Tests for the Alonomic (Service B) tools (mocked /business-service/api/v1/).

These exercise the login-then-call flow, read-only tools, the parcel mutation
tools (with ordering enabled — the gate itself is in test_guardrails.py), the
address book, and the static status reference.
"""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from alopeyk_mcp.client import _clear_token_cache
from alopeyk_mcp.server import build_server

from .conftest import structured

BUSINESS = "https://api.alopeyk.test/business-service/api/v1"
LOGIN = f"{BUSINESS}/login"


@pytest.fixture(autouse=True)
def _reset_token_cache():
    _clear_token_cache()
    yield
    _clear_token_cache()


@pytest.fixture
def al_server(set_instance):
    """Alonomic instance via email/password, ordering enabled."""
    set_instance(
        "default",
        email="ops@example.com",
        password="secret",
        enable_ordering=True,
        default=True,
    )
    return build_server()


@pytest.fixture
def login_route():
    return respx.post(LOGIN).mock(
        return_value=httpx.Response(200, json={"token": "biz-token"})
    )


async def _call(server, name: str, args: dict) -> dict:
    return structured(await server.call_tool(name, args))


def _body(route) -> dict:
    return json.loads(route.calls.last.request.content.decode())


@respx.mock
async def test_login_reports_method(al_server, login_route) -> None:
    result = await _call(al_server, "alonomic_login", {})
    assert result["authenticated"] is True
    assert result["method"] == "login"
    assert "biz-token" not in repr(result)


@respx.mock
async def test_login_without_credentials_errors(set_instance) -> None:
    set_instance("default", access_token="tok", default=True)
    server = build_server()
    result = await _call(server, "alonomic_login", {})
    assert result["error_type"] == "api_error"


@respx.mock
async def test_get_me_logs_in_then_calls(al_server, login_route) -> None:
    me = respx.get(f"{BUSINESS}/me").mock(
        return_value=httpx.Response(
            200, json={"id": 1, "name": "Biz", "credit": 500000}
        )
    )
    result = await _call(al_server, "alonomic_get_me", {})
    assert login_route.called and me.called
    assert me.calls.last.request.headers["Authorization"] == "Bearer biz-token"
    assert result["credit"] == 500000


@respx.mock
async def test_get_days(al_server, login_route) -> None:
    route = respx.get(f"{BUSINESS}/days").mock(
        return_value=httpx.Response(200, json={"data": ["today", "tomorrow"]})
    )
    result = await _call(al_server, "alonomic_get_days", {})
    assert route.called
    assert "data" in result


@respx.mock
async def test_get_days_index(al_server, login_route) -> None:
    route = respx.get(f"{BUSINESS}/days/index").mock(
        return_value=httpx.Response(
            200, json={"data": [{"same": True, "next": True}]}
        )
    )
    result = await _call(al_server, "alonomic_get_days_index", {})
    assert route.called
    assert result["data"][0]["same"] is True


DROP = {"address": {"province": "Tehran", "city": "Tehran", "lat": 35.7, "lng": 51.4}}
PARCEL = {"size": 3, "value": 100000, "weight": 500, "is_packaging_required": 1}
PICKUP = {
    "date": "2026-06-01",
    "date_type": "next",
    "address": {"lat": 35.7, "lng": 51.4, "address": "Origin st"},
}


@respx.mock
async def test_create_parcel_ok(al_server, login_route) -> None:
    route = respx.post(f"{BUSINESS}/parcels").mock(
        return_value=httpx.Response(200, json={"data": {"id": 99}})
    )
    result = await _call(
        al_server,
        "alonomic_create_parcel",
        {"drop": DROP, "parcel": PARCEL, "pickup": PICKUP},
    )
    assert route.called
    body = _body(route)
    assert body["drop"] == DROP
    assert body["parcel"]["size"] == 3
    assert body["pickup"]["date_type"] == "next"
    assert result["data"]["id"] == 99


@respx.mock
async def test_create_parcel_bad_date_type(al_server, login_route) -> None:
    route = respx.post(f"{BUSINESS}/parcels").mock(
        return_value=httpx.Response(200, json={})
    )
    bad_pickup = {**PICKUP, "date_type": "someday"}
    result = await _call(
        al_server,
        "alonomic_create_parcel",
        {"drop": DROP, "parcel": PARCEL, "pickup": bad_pickup},
    )
    assert result["error_type"] == "validation_error"
    assert not route.called


@respx.mock
async def test_create_parcel_requires_pickup_address(al_server, login_route) -> None:
    route = respx.post(f"{BUSINESS}/parcels").mock(
        return_value=httpx.Response(200, json={})
    )
    pickup_no_addr = {"date": "2026-06-01", "date_type": "same"}
    result = await _call(
        al_server,
        "alonomic_create_parcel",
        {"drop": DROP, "parcel": PARCEL, "pickup": pickup_no_addr},
    )
    assert result["error_type"] == "validation_error"
    assert not route.called


@respx.mock
async def test_get_parcel(al_server, login_route) -> None:
    route = respx.get(f"{BUSINESS}/parcels/99").mock(
        return_value=httpx.Response(200, json={"data": {"id": 99, "status": "new"}})
    )
    result = await _call(al_server, "alonomic_get_parcel", {"parcel_id": 99})
    assert route.called
    assert result["data"]["status"] == "new"


@respx.mock
async def test_update_parcel_sends_only_given_fields(al_server, login_route) -> None:
    route = respx.put(f"{BUSINESS}/parcels/99").mock(
        return_value=httpx.Response(200, json={"data": {"updated": True}})
    )
    await _call(
        al_server,
        "alonomic_update_parcel",
        {"parcel_id": 99, "parcel": {"value": 200000}},
    )
    body = _body(route)
    assert body == {"parcel": {"value": 200000}}


@respx.mock
async def test_cancel_parcel_204(al_server, login_route) -> None:
    route = respx.delete(f"{BUSINESS}/parcels/99").mock(
        return_value=httpx.Response(204)
    )
    result = await _call(al_server, "alonomic_cancel_parcel", {"parcel_id": 99})
    assert route.called
    assert result == {"cancelled": True, "parcel_id": 99}


@respx.mock
async def test_calc_parcel(al_server, login_route) -> None:
    route = respx.post(f"{BUSINESS}/parcels/calc").mock(
        return_value=httpx.Response(
            200,
            json={"id": 1, "length": 30, "width": 20, "height": 10, "worth": 95000},
        )
    )
    result = await _call(
        al_server,
        "alonomic_calc_parcel",
        {
            "drop": {"address": {"province": "Tehran", "city": "Tehran"}},
            "parcel": {"size": 3, "value": 100000, "weight": 500},
        },
    )
    assert route.called
    assert result["worth"] == 95000


@respx.mock
async def test_calc_parcel_allows_pickup_without_address(
    al_server, login_route
) -> None:
    route = respx.post(f"{BUSINESS}/parcels/calc").mock(
        return_value=httpx.Response(200, json={"worth": 1})
    )
    await _call(
        al_server,
        "alonomic_calc_parcel",
        {
            "drop": {"address": {"province": "Tehran", "city": "Tehran"}},
            "parcel": {"size": 3, "value": 100000, "weight": 500},
            "pickup": {
                "date_type": "same",
                "date": "2026-06-01",
                "address": {"province": "Tehran", "city": "Tehran"},
            },
        },
    )
    body = _body(route)
    assert body["pickup"]["date_type"] == "same"


@respx.mock
async def test_get_parcel_sizes(al_server, login_route) -> None:
    route = respx.get(f"{BUSINESS}/parcels/size").mock(
        return_value=httpx.Response(200, json={"data": [{"size": 1}]})
    )
    result = await _call(al_server, "alonomic_get_parcel_sizes", {})
    assert route.called
    assert "data" in result


@respx.mock
async def test_get_saved_addresses(al_server, login_route) -> None:
    route = respx.get(f"{BUSINESS}/pickup-saved-addresses").mock(
        return_value=httpx.Response(200, json={"data": [{"id": 1}]})
    )
    result = await _call(al_server, "alonomic_get_saved_addresses", {})
    assert route.called
    assert result["data"][0]["id"] == 1


@respx.mock
async def test_add_saved_address(al_server, login_route) -> None:
    route = respx.post(f"{BUSINESS}/pickup-saved-addresses").mock(
        return_value=httpx.Response(200, json={"data": {"id": 5}})
    )
    await _call(
        al_server,
        "alonomic_add_saved_address",
        {
            "title": "Office",
            "lat": 35.7,
            "lng": 51.4,
            "address": "Some st",
            "person_name": "Ali",
        },
    )
    body = _body(route)
    assert body["title"] == "Office"
    assert body["lat"] == 35.7
    assert body["person_name"] == "Ali"
    assert "person_phone" not in body


@respx.mock
async def test_add_saved_address_works_when_ordering_off(
    set_instance, login_route
) -> None:
    set_instance(
        "default",
        email="ops@example.com",
        password="secret",
        enable_ordering=False,
        default=True,
    )
    server = build_server()
    route = respx.post(f"{BUSINESS}/pickup-saved-addresses").mock(
        return_value=httpx.Response(200, json={"data": {"id": 5}})
    )
    result = await _call(
        server,
        "alonomic_add_saved_address",
        {"title": "Home", "lat": 35.7, "lng": 51.4, "address": "X"},
    )
    assert route.called
    assert "error" not in result


@respx.mock
async def test_add_saved_address_validates_coords(al_server, login_route) -> None:
    route = respx.post(f"{BUSINESS}/pickup-saved-addresses").mock(
        return_value=httpx.Response(200, json={})
    )
    result = await _call(
        al_server,
        "alonomic_add_saved_address",
        {"title": "Bad", "lat": 999, "lng": 51.4, "address": "X"},
    )
    assert result["error_type"] == "validation_error"
    assert not route.called


@respx.mock
async def test_delete_saved_address_204(al_server, login_route) -> None:
    route = respx.delete(f"{BUSINESS}/pickup-saved-addresses/5").mock(
        return_value=httpx.Response(204)
    )
    result = await _call(
        al_server, "alonomic_delete_saved_address", {"address_id": 5}
    )
    assert route.called
    assert result == {"deleted": True, "address_id": 5}


async def test_parcel_statuses(al_server) -> None:
    result = await _call(al_server, "alonomic_parcel_statuses", {})
    statuses = result["statuses"]
    assert statuses["new"] == "ثبت شد"
    assert statuses["delivered"] == "تحویل داده شد"
    assert statuses["cancelled"] == "لغو شده"
    assert len(statuses) == 10


async def test_parcel_statuses_works_without_credentials(set_instance) -> None:
    server = build_server()
    result = await _call(server, "alonomic_parcel_statuses", {})
    assert result["statuses"]["picked"] == "جمع‌آوری شده"
