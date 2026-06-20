from __future__ import annotations

import logging

from mcp.server.fastmcp import FastMCP

from . import prompts
from .config import get_settings
from .tools import alonomic, common, docs, location, ondemand_misc, orders, pricing

SERVER_NAME = "alopeyk-mcp"

SERVER_INSTRUCTIONS = (
    "MCP server wrapping Alopeyk (الوپیک), an Iranian on-demand delivery & "
    "logistics company. It covers TWO API services in one process: the "
    "On-Demand API (/api/v2/, tools prefixed 'alopeyk_') for address lookup, "
    "pricing, orders, config/profile, coupons, loyalty, and URL helpers; and "
    "the Alonomic (الونومیک) business API (/business-service/api/v1/, tools "
    "prefixed 'alonomic_') for parcels, pickup days, saved addresses, and box "
    "sizes. On-Demand authenticates with a pre-issued JWT (access_token, sent "
    "as 'Authorization: Bearer <token>'); Alonomic authenticates with an "
    "email/password login (cached token, re-login on 401) or a pre-issued "
    "alonomic_token. Every call sends 'X-Requested-With: XMLHttpRequest'. A "
    "per-instance 'enable_ordering' flag (default off) gates creating/updating/"
    "cancelling/finishing real deliveries and parcels (and loyalty buys); a "
    "master 'read_only' forces it off. When the gate is off the tool returns a "
    "structured refusal without calling the API. Many named instances = "
    "different accounts/environments; every API tool accepts an optional "
    "'instance'. Call 'list_instances' to see configured instances (never "
    "secrets) and 'alopeyk_docs' for an overview. This is an unofficial, "
    "community-built integration."
)


def build_server() -> FastMCP:
    """Build and return a configured :class:`FastMCP` server.

    Registers every tool module plus the prompts and applies the configured log
    level. This is the single entry point used by the CLI, tests, and the smoke
    test.
    """
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO)
    )

    mcp = FastMCP(name=SERVER_NAME, instructions=SERVER_INSTRUCTIONS)

    location.register(mcp)
    pricing.register(mcp)
    orders.register(mcp)
    ondemand_misc.register(mcp)
    alonomic.register(mcp)
    common.register(mcp)
    docs.register(mcp)
    prompts.register(mcp)

    return mcp

mcp = build_server()
