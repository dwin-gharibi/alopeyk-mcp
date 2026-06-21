"""Tests for the catalog, the ``alopeyk_docs`` tool, ``list_instances``, and
``healthcheck``."""

from __future__ import annotations

import httpx

from alopeyk_mcp import catalog
from alopeyk_mcp.server import build_server

from .conftest import structured

CATALOG_NAMES = {t["name"] for t in catalog.TOOLS}


def test_catalog_service_metadata() -> None:
    assert catalog.SERVICE["name"] == "Alopeyk"
    assert catalog.SERVICE["persian_name"] == "الوپیک"
    assert catalog.SERVICE["ondemand_base_url"] == "https://api.alopeyk.com/api/v2/"
    assert (
        catalog.SERVICE["business_base_url"]
        == "https://api.alopeyk.com/business-service/api/v1/"
    )
    assert "X-Requested-With" in catalog.SERVICE["auth"]


async def test_catalog_matches_registered_tools() -> None:
    tools = await build_server().list_tools()
    assert {t.name for t in tools} == CATALOG_NAMES


def test_catalog_covers_both_services() -> None:
    assert len(CATALOG_NAMES) == 34
    for required in (
        "alopeyk_get_address",
        "alopeyk_location_suggestion",
        "alopeyk_get_price",
        "alopeyk_get_batch_price",
        "alopeyk_create_order",
        "alopeyk_get_order",
        "alopeyk_cancel_order",
        "alopeyk_finish_order",
        "alopeyk_get_config",
        "alopeyk_get_profile",
        "alopeyk_validate_coupon",
        "alopeyk_loyalty_products",
        "alopeyk_tracking_url",
        "alopeyk_print_invoice_url",
        "alopeyk_payment_route",
        "alopeyk_transport_types",
        "alopeyk_cities",
        "alonomic_login",
        "alonomic_get_me",
        "alonomic_get_days",
        "alonomic_get_days_index",
        "alonomic_create_parcel",
        "alonomic_get_parcel",
        "alonomic_update_parcel",
        "alonomic_cancel_parcel",
        "alonomic_calc_parcel",
        "alonomic_get_parcel_sizes",
        "alonomic_get_saved_addresses",
        "alonomic_add_saved_address",
        "alonomic_delete_saved_address",
        "alonomic_parcel_statuses",
    ):
        assert required in CATALOG_NAMES


def test_catalog_marks_ordering_and_services() -> None:
    for name in (
        "alopeyk_create_order",
        "alopeyk_cancel_order",
        "alopeyk_finish_order",
        "alonomic_create_parcel",
        "alonomic_update_parcel",
        "alonomic_cancel_parcel",
    ):
        tool = catalog.tool_by_name(name)
        assert tool is not None
        assert tool["ordering"] is True
        assert tool["auth"] is True
    assert catalog.tool_by_name("alopeyk_get_price")["service"] == "ondemand"
    assert catalog.tool_by_name("alonomic_get_me")["service"] == "alonomic"
    tt = catalog.tool_by_name("alopeyk_transport_types")
    assert tt["service"] == "local"
    assert tt["auth"] is False


def test_catalog_tool_by_name() -> None:
    tool = catalog.tool_by_name("alopeyk_get_price")
    assert tool is not None
    assert tool["endpoint"] == "orders/price/calc"
    assert catalog.tool_by_name("nope") is None


async def test_docs_tool_overview() -> None:
    result = structured(await build_server().call_tool("alopeyk_docs", {}))
    assert result["service"]["name"] == "Alopeyk"
    assert "docs.alopeyk.com" in result["docs_url"]
    names = {t["name"] for t in result["tools"]}
    assert names == CATALOG_NAMES


async def test_docs_tool_single_topic_both_services() -> None:
    for topic in ("alopeyk_get_price", "alonomic_create_parcel"):
        result = structured(
            await build_server().call_tool("alopeyk_docs", {"topic": topic})
        )
        assert result["tool"]["name"] == topic
        assert "alopeyk.com" in result["docs_url"]


async def test_docs_tool_unknown_topic() -> None:
    result = structured(
        await build_server().call_tool("alopeyk_docs", {"topic": "zzz-nope"})
    )
    assert result["error_type"] == "validation_error"
    assert "zzz-nope" in result["error"]


async def test_list_instances_hides_secrets(set_instance) -> None:
    set_instance(
        "biz",
        access_token="super-secret-jwt",
        email="ops@example.com",
        password="super-secret-pass",
        enable_ordering=True,
        default=True,
    )
    set_instance("sbx", environment="sandbox", access_token="another-secret")
    result = structured(await build_server().call_tool("list_instances", {}))
    assert result["default_instance"] == "biz"
    flat = repr(result)
    assert "super-secret-jwt" not in flat
    assert "super-secret-pass" not in flat
    assert "another-secret" not in flat
    by_name = {i["name"]: i for i in result["instances"]}
    assert by_name["biz"]["has_ondemand_credentials"] is True
    assert by_name["biz"]["has_alonomic_credentials"] is True
    assert by_name["biz"]["alonomic_auth_method"] == "login"
    assert by_name["biz"]["enable_ordering"] is True
    assert by_name["biz"]["ordering_allowed"] is True
    assert by_name["biz"]["environment"] == "production"
    assert by_name["sbx"]["environment"] == "sandbox"
    assert by_name["sbx"]["enable_ordering"] is False
    assert "access_token" not in by_name["biz"]
    assert "password" not in by_name["biz"]
    assert "email" not in by_name["biz"]


async def test_list_instances_reports_alonomic_token_method(set_instance) -> None:
    set_instance("biz", alonomic_token="ALTOKEN", default=True)
    result = structured(await build_server().call_tool("list_instances", {}))
    flat = repr(result)
    assert "ALTOKEN" not in flat
    by_name = {i["name"]: i for i in result["instances"]}
    assert by_name["biz"]["alonomic_auth_method"] == "alonomic_token"
    assert by_name["biz"]["has_alonomic_credentials"] is True


async def test_healthcheck_reports_reachable(set_instance, respx_mock) -> None:
    set_instance("default", access_token="tok", default=True)
    respx_mock.get("https://api.alopeyk.test/api/v2/config").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )
    result = structured(await build_server().call_tool("healthcheck", {}))
    assert result["reachable"] is True
    assert result["status"] == "ok"


async def test_healthcheck_without_token_errors(set_instance) -> None:
    set_instance("default", default=True)
    result = structured(await build_server().call_tool("healthcheck", {}))
    assert result["error_type"] == "api_error"
