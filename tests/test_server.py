from __future__ import annotations
from alopeyk_mcp import __version__, build_server, catalog

NO_INSTANCE = {"alopeyk_docs", "list_instances"}

CATALOG_NAMES = {t["name"] for t in catalog.TOOLS}

EXPECTED_TOOLS = {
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
    "healthcheck",
    "list_instances",
    "alopeyk_docs",
}

GATED_TOOLS = (
    "alopeyk_create_order",
    "alopeyk_cancel_order",
    "alopeyk_finish_order",
    "alonomic_create_parcel",
    "alonomic_update_parcel",
    "alonomic_cancel_parcel",
)


def test_version() -> None:
    assert __version__ == "0.1.0"


def test_server_name() -> None:
    assert build_server().name == "alopeyk-mcp"


async def test_all_catalog_tools_registered() -> None:
    tools = await build_server().list_tools()
    names = {t.name for t in tools}
    assert names == CATALOG_NAMES
    assert names == EXPECTED_TOOLS
    assert len(tools) == len(EXPECTED_TOOLS)


async def test_tool_count_breakdown() -> None:
    names = {t["name"] for t in catalog.TOOLS}
    ondemand = {n for n in names if n.startswith("alopeyk_") and n != "alopeyk_docs"}
    alonomic = {n for n in names if n.startswith("alonomic_")}
    meta = {"healthcheck", "list_instances", "alopeyk_docs"}
    assert len(ondemand) == 17
    assert len(alonomic) == 14
    assert len(meta) == 3
    assert len(names) == 34


async def test_every_tool_has_description_and_instance() -> None:
    tools = await build_server().list_tools()
    for tool in tools:
        assert tool.description and tool.description.strip(), (
            f"{tool.name} missing description"
        )
        props = (tool.inputSchema or {}).get("properties", {})
        if tool.name in NO_INSTANCE:
            assert "instance" not in props, f"{tool.name} should not take instance"
        else:
            assert "instance" in props, f"{tool.name} missing instance param"


async def test_gated_tools_warn_in_description() -> None:
    tools = {t.name: t for t in await build_server().list_tools()}
    for name in GATED_TOOLS:
        desc = tools[name].description
        assert "REAL" in desc or "WARNING" in desc or "gated" in desc, (
            f"{name} description should warn about real / gated actions"
        )


async def test_prompts_registered() -> None:
    prompts = await build_server().list_prompts()
    names = {p.name for p in prompts}
    assert {
        "quote_delivery",
        "create_delivery_safely",
        "track_order",
        "alonomic_send_parcel",
        "address_book",
    } <= names
