"""Tests for the On-Demand location tools (mocked /api/v2/locations)."""

from __future__ import annotations

import httpx
import pytest
import respx

from alopeyk_mcp.server import build_server

from .conftest import structured

ONDEMAND = "https://api.alopeyk.test/api/v2"
LOCATIONS = f"{ONDEMAND}/locations"


@pytest.fixture
def od_server(set_instance):
    set_instance("default", access_token="tok", default=True)
    return build_server()


async def _call(server, name: str, args: dict) -> dict:
    return structured(await server.call_tool(name, args))


@respx.mock
async def test_get_address_reverse_geocode(od_server) -> None:
    route = respx.get(LOCATIONS).mock(
        return_value=httpx.Response(200, json={"data": {"address": "Tehran"}})
    )
    result = await _call(
        od_server, "alopeyk_get_address", {"lat": 35.7, "lng": 51.4}
    )
    assert route.called
    sent = str(route.calls.last.request.url)
    assert "latlng=35.7%2C51.4" in sent or "latlng=35.7,51.4" in sent
    assert route.calls.last.request.headers["Authorization"] == "Bearer tok"
    assert result["data"]["address"] == "Tehran"


@respx.mock
async def test_get_address_validates_coordinates(od_server) -> None:
    route = respx.get(LOCATIONS).mock(
        return_value=httpx.Response(200, json={})
    )
    result = await _call(
        od_server, "alopeyk_get_address", {"lat": 999, "lng": 51.4}
    )
    assert result["error_type"] == "validation_error"
    assert not route.called


@respx.mock
async def test_location_suggestion_with_bias(od_server) -> None:
    route = respx.get(LOCATIONS).mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    await _call(
        od_server,
        "alopeyk_location_suggestion",
        {"input": "Valiasr", "latlng": "35.7,51.4"},
    )
    sent = str(route.calls.last.request.url)
    assert "input=Valiasr" in sent
    assert "location=35.7" in sent


@respx.mock
async def test_location_suggestion_without_bias(od_server) -> None:
    route = respx.get(LOCATIONS).mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    await _call(od_server, "alopeyk_location_suggestion", {"input": "Azadi"})
    sent = str(route.calls.last.request.url)
    assert "input=Azadi" in sent
    assert "location=" not in sent


@respx.mock
async def test_location_suggestion_empty_input_validation(od_server) -> None:
    route = respx.get(LOCATIONS).mock(
        return_value=httpx.Response(200, json={})
    )
    result = await _call(
        od_server, "alopeyk_location_suggestion", {"input": "  "}
    )
    assert result["error_type"] == "validation_error"
    assert not route.called
