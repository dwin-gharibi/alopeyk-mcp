from __future__ import annotations
from typing import Any
from mcp.server.fastmcp import FastMCP

from ..client import ONDEMAND, AlopeykClient
from ..config import get_settings
from ..guardrails import (
    CITIES,
    TRANSPORT_TYPES,
    GuardrailError,
    validate_id,
    validate_non_empty_string,
    validate_payment_gateway,
)
from ._base import run_with_client
from ._exec import as_dict, build_params


def register(mcp: FastMCP) -> None:
    """Register the On-Demand misc + URL/static helper tools on ``mcp``."""

    @mcp.tool()
    async def alopeyk_get_config(instance: str | None = None) -> dict[str, Any]:
        """Get the On-Demand service configuration (read-only).

        Persian purpose: دریافت تنظیمات سرویس آن‌دیمند. Requires an access_token.
        Maps to ``GET /api/v2/config``. Returns service-wide settings (pricing
        params, supported types, limits, ...).

        Args:
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            return as_dict(await client.get_json("config", service=ONDEMAND))

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alopeyk_get_profile(instance: str | None = None) -> dict[str, Any]:
        """Get the authenticated user's profile and wallet credit (read-only).

        Persian purpose: دریافت پروفایل و اعتبار کاربر. Requires an access_token.
        Maps to ``GET /api/v2/show-profile?columns=*,credit``.

        Args:
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            params = build_params(columns="*,credit")
            return as_dict(
                await client.get_json(
                    "show-profile", service=ONDEMAND, params=params
                )
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alopeyk_validate_coupon(
        code: str,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Validate a discount coupon code (read-only).

        Persian purpose: بررسی اعتبار کد تخفیف. Requires an access_token. Maps to
        ``POST /api/v2/coupons`` with body ``{code}``.

        Args:
            code: The coupon code to validate.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            body = {"code": validate_non_empty_string(code, field="code")}
            return as_dict(
                await client.post_json("coupons", service=ONDEMAND, json=body)
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alopeyk_loyalty_products(
        product_id: int | None = None,
        buy: bool = False,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """List loyalty products, or buy one — buying is gated by enable_ordering.

        Persian purpose: مشاهده محصولات وفاداری یا خرید یک محصول. Requires an
        access_token. Listing (``buy=false``) maps to ``GET
        /api/v2/loyalty/customer/products/{id?}``. Buying (``buy=true``) maps to
        ``POST /api/v2/loyalty/customer/products/{id}`` and spends loyalty
        points/credit — it requires ``enable_ordering=true`` (and
        ``read_only=false``), otherwise it returns
        ``{"error": "ordering_disabled", ...}`` without contacting the API.

        Args:
            product_id: Optional loyalty product id (required when ``buy=true``).
            buy: When true, purchase the product (a real, gated action).
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            if buy and product_id is None:
                raise GuardrailError(
                    "product_id is required when buy=true (the product to "
                    "purchase)."
                )
            pid = (
                validate_id(product_id, field="product_id")
                if product_id is not None
                else None
            )
            suffix = f"/{pid}" if pid is not None else ""
            path = f"loyalty/customer/products{suffix}"
            if buy:
                return as_dict(
                    await client.post_json(path, service=ONDEMAND, json={})
                )
            return as_dict(await client.get_json(path, service=ONDEMAND))

        return await run_with_client(instance, _call, require_ordering=bool(buy))


    @mcp.tool()
    async def alopeyk_tracking_url(
        order_token: str,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Build the public tracking URL for an order token (no network call).

        Persian purpose: ساخت لینک رهگیری سفارش. Returns ``<tracking>#/<token>``
        where the tracking base comes from the instance's environment
        (production vs sandbox). No request is sent.

        Args:
            order_token: The order's tracking token (from a created order).
            instance: Configured instance whose tracking base URL to use.
        """
        try:
            config = get_settings().resolve(instance)
        except ValueError as exc:
            return {"error": str(exc), "error_type": "configuration_error"}
        try:
            token = validate_non_empty_string(order_token, field="order_token")
        except Exception as exc:
            return {"error": str(exc), "error_type": "validation_error"}
        base = config.resolved_tracking_url.rstrip("/")
        return {"tracking_url": f"{base}/#/{token}", "order_token": token}

    @mcp.tool()
    async def alopeyk_print_invoice_url(
        order_id: int,
        order_token: str,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Build the printable invoice URL for an order (no network call).

        Persian purpose: ساخت لینک چاپ فاکتور سفارش. Returns a URL on the
        On-Demand host for printing the order's invoice. No request is sent.

        Args:
            order_id: Numeric id of the order.
            order_token: The order's token.
            instance: Configured instance whose On-Demand base URL to use.
        """
        try:
            config = get_settings().resolve(instance)
        except ValueError as exc:
            return {"error": str(exc), "error_type": "configuration_error"}
        try:
            oid = validate_id(order_id, field="order_id")
            token = validate_non_empty_string(order_token, field="order_token")
        except Exception as exc:
            return {"error": str(exc), "error_type": "validation_error"}
        base = config.resolved_ondemand_base_url.rstrip("/")
        return {
            "invoice_url": f"{base}/orders/{oid}/invoice?token={token}",
            "order_id": oid,
        }

    @mcp.tool()
    async def alopeyk_payment_route(
        user_id: int,
        amount: int,
        gateway: str = "saman",
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Build a wallet top-up payment route URL (no network call).

        Persian purpose: ساخت مسیر پرداخت برای شارژ کیف پول. Returns a payment URL
        on the On-Demand host for the chosen gateway. No request is sent.

        Args:
            user_id: Numeric id of the user to credit.
            amount: Amount to top up (in the account's currency unit).
            gateway: Payment gateway, ``saman`` or ``zarinpal`` (default saman).
            instance: Configured instance whose On-Demand base URL to use.
        """
        try:
            config = get_settings().resolve(instance)
        except ValueError as exc:
            return {"error": str(exc), "error_type": "configuration_error"}
        try:
            uid = validate_id(user_id, field="user_id")
            amt = validate_id(amount, field="amount", positive=True)
            gw = validate_payment_gateway(gateway)
        except Exception as exc:
            return {"error": str(exc), "error_type": "validation_error"}
        base = config.resolved_ondemand_base_url.rstrip("/")
        return {
            "payment_url": (
                f"{base}/payments/{gw}?user_id={uid}&amount={amt}"
            ),
            "gateway": gw,
            "amount": amt,
        }

    @mcp.tool()
    async def alopeyk_transport_types(
        instance: str | None = None,
    ) -> dict[str, Any]:
        """List the available transport (vehicle) types (static, no network).

        Persian purpose: فهرست انواع وسیله نقلیه. Returns the known transport
        types used by the pricing/order tools. No request is sent.

        Args:
            instance: Accepted for symmetry; ignored (static data).
        """
        return {"transport_types": list(TRANSPORT_TYPES)}

    @mcp.tool()
    async def alopeyk_cities(instance: str | None = None) -> dict[str, Any]:
        """List the cities served by Alopeyk On-Demand (static, no network).

        Persian purpose: فهرست شهرهای تحت پوشش. Returns the static list of
        supported city slugs. No request is sent.

        Args:
            instance: Accepted for symmetry; ignored (static data).
        """
        return {"cities": list(CITIES)}
