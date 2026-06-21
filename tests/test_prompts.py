"""Tests for the MCP prompts exposed by alopeyk-mcp."""

from __future__ import annotations

import pytest

from alopeyk_mcp.server import build_server

EXPECTED_PROMPTS = {
    "quote_delivery",
    "create_delivery_safely",
    "track_order",
    "alonomic_send_parcel",
    "address_book",
}


async def test_list_prompts_present_with_descriptions() -> None:
    prompts = await build_server().list_prompts()
    names = {p.name for p in prompts}
    assert EXPECTED_PROMPTS <= names
    for prompt in prompts:
        assert prompt.description and prompt.description.strip(), (
            f"prompt {prompt.name} has an empty description"
        )


@pytest.mark.parametrize("name", sorted(EXPECTED_PROMPTS))
async def test_render_prompt_returns_messages(name) -> None:
    server = build_server()
    result = await server.get_prompt(name, {})
    assert result.messages, f"prompt {name} rendered no messages"
    for msg in result.messages:
        text = getattr(msg.content, "text", None)
        assert text and text.strip(), f"prompt {name} produced empty message text"


async def test_quote_delivery_mentions_tools() -> None:
    server = build_server()
    result = await server.get_prompt(
        "quote_delivery", {"origin": "A", "destination": "B"}
    )
    text = " ".join(m.content.text for m in result.messages)
    assert "alopeyk_get_price" in text
    assert "alopeyk_location_suggestion" in text or "alopeyk_get_address" in text


async def test_create_delivery_safely_warns_about_enable_ordering() -> None:
    server = build_server()
    result = await server.get_prompt(
        "create_delivery_safely",
        {"origin": "A", "destination": "B", "transport_type": "motorbike"},
    )
    text = " ".join(m.content.text for m in result.messages)
    assert "enable_ordering" in text
    assert "list_instances" in text
    assert "alopeyk_create_order" in text


async def test_track_order_uses_get_order_and_tracking() -> None:
    server = build_server()
    result = await server.get_prompt("track_order", {"order_id": "42"})
    text = " ".join(m.content.text for m in result.messages)
    assert "alopeyk_get_order" in text
    assert "alopeyk_tracking_url" in text
    assert "42" in text


async def test_alonomic_send_parcel_walks_flow() -> None:
    server = build_server()
    result = await server.get_prompt("alonomic_send_parcel", {})
    text = " ".join(m.content.text for m in result.messages)
    assert "alonomic_login" in text
    assert "alonomic_calc_parcel" in text
    assert "alonomic_create_parcel" in text
    assert "enable_ordering" in text


async def test_address_book_lists_tools() -> None:
    server = build_server()
    result = await server.get_prompt("address_book", {})
    text = " ".join(m.content.text for m in result.messages)
    assert "alonomic_get_saved_addresses" in text
    assert "alonomic_get_parcel_sizes" in text
