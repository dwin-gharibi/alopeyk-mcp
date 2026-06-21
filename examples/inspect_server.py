from __future__ import annotations

import asyncio
import json

from alopeyk_mcp import catalog
from alopeyk_mcp.server import build_server


async def _run() -> None:
    server = build_server()
    print(f"Server: {server.name}\n")

    print(f"Service: {catalog.SERVICE['name']} ({catalog.SERVICE['persian_name']})")
    print(f"  On-Demand base : {catalog.ONDEMAND_BASE_URL}")
    print(f"  Alonomic base  : {catalog.BUSINESS_BASE_URL}")
    print(f"  tracking       : {catalog.TRACKING_URL}")
    print(f"  docs           : {catalog.DOCS_BASE_URL}\n")

    tools = await server.list_tools()
    print(f"{len(tools)} tools registered:\n")
    for tool in sorted(tools, key=lambda t: t.name):
        summary = (tool.description or "").strip().splitlines()
        first_line = summary[0] if summary else "(no description)"
        props = (tool.inputSchema or {}).get("properties", {})
        required = (tool.inputSchema or {}).get("required", [])
        params = ", ".join(sorted(props)) or "(none)"
        print(f"- {tool.name}")
        print(f"    {first_line}")
        print(f"    params: {params}")
        if required:
            print(f"    required: {', '.join(required)}")
        print()

    prompts = await server.list_prompts()
    print(f"{len(prompts)} prompts registered:\n")
    for prompt in sorted(prompts, key=lambda p: p.name):
        print(f"- {prompt.name}: {(prompt.description or '').strip()}")
    print()

    example = next(
        (t for t in tools if t.name == "alopeyk_create_order"), None
    )
    if example is not None:
        print("Full input schema for alopeyk_create_order:")
        print(json.dumps(example.inputSchema, indent=2, ensure_ascii=False))


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
