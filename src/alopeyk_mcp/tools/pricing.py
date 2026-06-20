from __future__ import annotations
from typing import Any

from mcp.server.fastmcp import FastMCP

from ..client import ONDEMAND, AlopeykClient
from ..guardrails import (
    validate_addresses,
    validate_batch_orders,
    validate_transport_type,
)
from ._base import run_with_client
from ._exec import as_dict, build_body


def register(mcp: FastMCP) -> None:
    """Register the On-Demand pricing tools on ``mcp``."""

    @mcp.tool()
    async def alopeyk_get_price(
        transport_type: str,
        addresses: list[dict],
        has_return: bool = False,
        cashed: bool = False,
        optimize: bool = False,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Calculate the price for a delivery between stops (read-only).

        Persian purpose: محاسبه قیمت یک سفارش. On-Demand, requires an
        access_token. This does NOT create an order. Maps to
        ``POST /api/v2/orders/price/calc``. The response includes ``status``,
        ``price``, ``credit``, ``distance``, ``duration``, ``user_credit``, and
        ``price_with_return``.

        Args:
            transport_type: Vehicle class (e.g. motorbike, motor_taxi, cargo,
                cargo_s, car). See alopeyk_transport_types.
            addresses: Ordered stops, each ``{type, lat, lng}`` — one
                ``type="origin"`` followed by one or more
                ``type="destination"``.
            has_return: Whether the courier returns to the origin (default
                false).
            cashed: Whether the delivery is cash-on-delivery (default false).
            optimize: Whether to optimize the multi-stop route (default false).
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            body = build_body(
                transport_type=validate_transport_type(transport_type),
                addresses=validate_addresses(addresses),
                has_return=bool(has_return),
                cashed=bool(cashed),
                optimize=bool(optimize),
            )
            return as_dict(
                await client.post_json(
                    "orders/price/calc", service=ONDEMAND, json=body
                )
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alopeyk_get_batch_price(
        orders: list[dict],
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Calculate prices for up to 15 orders in one call (read-only).

        Persian purpose: محاسبه قیمت گروهی چند سفارش. On-Demand, requires an
        access_token. This does NOT create orders. Maps to ``POST
        /api/v2/orders/batch-price``.

        Args:
            orders: A list (max 15) of order objects, each shaped like the body
                of alopeyk_get_price (``transport_type`` + ``addresses`` + flags).
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            body = {"orders": validate_batch_orders(orders)}
            return as_dict(
                await client.post_json(
                    "orders/batch-price", service=ONDEMAND, json=body
                )
            )

        return await run_with_client(instance, _call)
