from __future__ import annotations
from typing import Any
from mcp.server.fastmcp import FastMCP

from ..client import ONDEMAND, AlopeykClient
from ..guardrails import (
    validate_addresses,
    validate_id,
    validate_non_empty_string,
    validate_transport_type,
)
from ._base import run_with_client
from ._exec import as_dict, build_body, build_params

_ORDER_COLUMNS = (
    "*,addresses,screenshot,progress,courier_info,next_address_any,"
    "customer,last_position_minimal,eta_minimal"
)


def register(mcp: FastMCP) -> None:
    """Register the On-Demand order tools on ``mcp``."""

    @mcp.tool()
    async def alopeyk_create_order(
        transport_type: str,
        addresses: list[dict],
        has_return: bool = False,
        cashed: bool = False,
        scheduled_at: str | None = None,
        discount_coupon: str | None = None,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Create a REAL delivery order — WARNING: this is billable.

        Persian purpose: ثبت یک سفارش واقعی. On-Demand, requires an access_token
        AND ``enable_ordering=true`` (and ``read_only=false``) on the instance;
        otherwise it returns ``{"error": "ordering_disabled", ...}`` without
        contacting the API. Maps to ``POST /api/v2/orders``.

        Dispatches a courier and charges the account. Confirm the addresses,
        transport type, and price (via alopeyk_get_price) before calling.

        Args:
            transport_type: Vehicle class (motorbike, motor_taxi, cargo,
                cargo_s, car).
            addresses: Ordered stops, each ``{type, lat, lng}`` — one origin and
                one or more destinations.
            has_return: Whether the courier returns to origin (default false).
            cashed: Whether the delivery is cash-on-delivery (default false).
            scheduled_at: Optional ISO timestamp to schedule the pickup.
            discount_coupon: Optional discount coupon code to apply.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            body = build_body(
                transport_type=validate_transport_type(transport_type),
                addresses=validate_addresses(addresses),
                has_return=bool(has_return),
                cashed=bool(cashed),
                scheduled_at=(
                    validate_non_empty_string(scheduled_at, field="scheduled_at")
                    if scheduled_at is not None
                    else None
                ),
                discount_coupon=(
                    validate_non_empty_string(
                        discount_coupon, field="discount_coupon"
                    )
                    if discount_coupon is not None
                    else None
                ),
            )
            return as_dict(
                await client.post_json("orders", service=ONDEMAND, json=body)
            )

        return await run_with_client(instance, _call, require_ordering=True)

    @mcp.tool()
    async def alopeyk_get_order(
        order_id: int,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Get one order with rich columns (status, courier, ETA) — read-only.

        Persian purpose: مشخصات کامل یک سفارش. On-Demand, requires an
        access_token. Maps to ``GET /api/v2/orders/{id}`` with a rich
        ``columns`` set (addresses, progress, courier_info, eta_minimal, ...).

        Args:
            order_id: Numeric id of the order to fetch.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            oid = validate_id(order_id, field="order_id")
            params = build_params(columns=_ORDER_COLUMNS)
            return as_dict(
                await client.get_json(
                    f"orders/{oid}", service=ONDEMAND, params=params
                )
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alopeyk_cancel_order(
        order_id: int,
        comment: str,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Cancel an order — WARNING: this changes a real delivery.

        Persian purpose: لغو یک سفارش. On-Demand, requires an access_token AND
        ``enable_ordering=true`` (and ``read_only=false``); otherwise it returns
        ``{"error": "ordering_disabled", ...}`` without contacting the API. Maps
        to ``GET /api/v2/orders/{id}/cancel?comment=<c>``.

        Args:
            order_id: Numeric id of the order to cancel.
            comment: Reason / note for the cancellation (required by Alopeyk).
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            oid = validate_id(order_id, field="order_id")
            params = build_params(
                comment=validate_non_empty_string(comment, field="comment")
            )
            return as_dict(
                await client.get_json(
                    f"orders/{oid}/cancel", service=ONDEMAND, params=params
                )
            )

        return await run_with_client(instance, _call, require_ordering=True)

    @mcp.tool()
    async def alopeyk_finish_order(
        order_id: int,
        comment: str | None = None,
        rate: int | None = None,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Finish/close an order, optionally rating it — WARNING: real delivery.

        Persian purpose: اتمام و امتیازدهی به یک سفارش. On-Demand, requires an
        access_token AND ``enable_ordering=true`` (and ``read_only=false``);
        otherwise it returns ``{"error": "ordering_disabled", ...}`` without
        contacting the API. Maps to ``POST /api/v2/orders/{id}/finish`` with body
        ``{comment, rate}``.

        Args:
            order_id: Numeric id of the order to finish.
            comment: Optional free-text comment about the delivery.
            rate: Optional courier rating (typically 1-5).
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            oid = validate_id(order_id, field="order_id")
            body = build_body(
                comment=(
                    validate_non_empty_string(comment, field="comment")
                    if comment is not None
                    else None
                ),
                rate=(
                    validate_id(rate, field="rate") if rate is not None else None
                ),
            )
            return as_dict(
                await client.post_json(
                    f"orders/{oid}/finish", service=ONDEMAND, json=body
                )
            )

        return await run_with_client(instance, _call, require_ordering=True)
