from __future__ import annotations

import asyncio

from alopeyk_mcp import catalog
from alopeyk_mcp.server import build_server

NO_INSTANCE = {"list_instances", "alopeyk_docs"}

EXPECTED_PROMPTS = {
    "quote_delivery",
    "create_delivery_safely",
    "track_order",
    "alonomic_send_parcel",
    "address_book",
}


async def _run() -> None:
    server = build_server()
    tools = await server.list_tools()
    names = {t.name for t in tools}

    catalog_names = {t["name"] for t in catalog.TOOLS}
    assert names == catalog_names, (
        f"tool set vs catalog mismatch: "
        f"missing_from_server={catalog_names - names}, "
        f"missing_from_catalog={names - catalog_names}"
    )

    for tool in tools:
        assert tool.description and tool.description.strip(), (
            f"tool {tool.name!r} has an empty description"
        )
        props = (tool.inputSchema or {}).get("properties", {})
        if tool.name in NO_INSTANCE:
            assert "instance" not in props, (
                f"local tool {tool.name!r} should not take an 'instance' arg"
            )
        else:
            assert "instance" in props, (
                f"tool {tool.name!r} is missing the 'instance' parameter"
            )

    prompts = await server.list_prompts()
    prompt_names = {p.name for p in prompts}
    assert EXPECTED_PROMPTS <= prompt_names, (
        f"missing prompts: {EXPECTED_PROMPTS - prompt_names}"
    )
    for prompt in prompts:
        assert prompt.description and prompt.description.strip(), (
            f"prompt {prompt.name!r} has an empty description"
        )

    ondemand = sum(
        1
        for t in catalog.TOOLS
        if t["name"].startswith("alopeyk_") and t["name"] != "alopeyk_docs"
    )
    alonomic = sum(1 for t in catalog.TOOLS if t["name"].startswith("alonomic_"))
    print(
        f"OK: {len(tools)} tools registered "
        f"({ondemand} On-Demand + {alonomic} Alonomic + 3 meta), all described, "
        f"instance args present, catalog in sync; "
        f"{len(prompts)} prompts registered and described."
    )


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
