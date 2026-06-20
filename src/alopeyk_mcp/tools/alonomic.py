from __future__ import annotations
from typing import Any
from mcp.server.fastmcp import FastMCP

from ..client import ALONOMIC, AlopeykClient
from ..config import get_settings
from ..guardrails import (
    GuardrailError,
    require_mapping,
    validate_date_type,
    validate_id,
    validate_latitude,
    validate_longitude,
    validate_non_empty_string,
)
from ._base import run_with_client
from ._exec import as_dict, build_body, prune

PARCEL_STATUSES: dict[str, str] = {
    "new": "ثبت شد",
    "pending": "ثبت شد",
    "picked": "جمع‌آوری شده",
    "loaded": "دریافت در انبار",
    "unloaded": "در حال توزیع",
    "delivered": "تحویل داده شد",
    "returning": "در حال عودت",
    "returned": "عودت به فرستنده",
    "cancelled": "لغو شده",
    "undelivered": "برگشت خورده",
}


def register(mcp: FastMCP) -> None:
    """Register all Alonomic (Service B) tools on ``mcp``."""

    @mcp.tool()
    async def alonomic_login(instance: str | None = None) -> dict[str, Any]:
        """Log in to Alonomic and cache the token (no token leaked).

        Persian purpose: ورود به سرویس الونومیک و کش‌کردن توکن. Runs the
        email/password login (``POST /business-service/api/v1/login``) and caches
        the returned token in memory for subsequent Alonomic calls. If the
        instance is configured with a pre-issued ``alonomic_token`` instead, it
        simply reports success. The token value is NEVER returned.

        Args:
            instance: Configured instance to log in (default when omitted).

        Returns:
            ``{authenticated: true, instance, method}`` on success, where
            ``method`` is ``"alonomic_token"`` or ``"login"``; otherwise a
            structured error.
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            ok = await client.login()
            return {
                "authenticated": bool(ok),
                "instance": instance or get_settings().default_instance,
                "method": client.alonomic_auth_method,
            }

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_get_me(instance: str | None = None) -> dict[str, Any]:
        """Get the Alonomic business account profile and credit (read-only).

        Persian purpose: دریافت اطلاعات حساب کاربری الونومیک. Logs in implicitly
        if needed. Maps to ``GET /business-service/api/v1/me``. Returns
        ``{id, name, phone_number, email, credit, final_credit}``.

        Args:
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            return as_dict(await client.get_json("me", service=ALONOMIC))

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_get_days(instance: str | None = None) -> dict[str, Any]:
        """Get today/tomorrow working pickup days (read-only).

        Persian purpose: دریافت روزهای کاری امروز و فردا. Maps to ``GET
        /business-service/api/v1/days``.

        Args:
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            return as_dict(await client.get_json("days", service=ALONOMIC))

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_get_days_index(
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Get the next 7 days with same/next-day availability (read-only).

        Persian purpose: تقویم ۷ روز آینده با امکان ارسال همان‌روز/روز بعد. Maps
        to ``GET /business-service/api/v1/days/index``. Each day is shaped like
        ``{same: bool, next: bool}``.

        Args:
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            return as_dict(await client.get_json("days/index", service=ALONOMIC))

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_create_parcel(
        drop: dict,
        parcel: dict,
        pickup: dict,
        delivery_proofs: dict | None = None,
        parcel_extra_params: dict | None = None,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Create a REAL business parcel — WARNING: this is billable.

        Persian purpose: ثبت یک مرسوله واقعی. Requires Alonomic credentials AND
        ``enable_ordering=true`` (and ``read_only=false``); otherwise it returns
        ``{"error": "ordering_disabled", ...}`` without contacting the API. Maps
        to ``POST /business-service/api/v1/parcels``.

        Args:
            drop: Drop-off, ``{address: {province, city, lat, lng, address,
                person_name, person_phone, plate_number, unit_number,
                postal_code, description}}``.
            parcel: Parcel details, ``{size:int, barcode?, invoice?, value:int,
                weight:int, is_packaging_required:0/1, is_label_required:0/1}``.
            pickup: Pickup, ``{date, date_type:"same"|"next", address: {lat, lng,
                address, person_name, person_phone, postal_code}}``.
            delivery_proofs: Optional ``{code, image, signature}``.
            parcel_extra_params: Optional ``{custom_field_1, custom_field_2}``.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            body = build_body(
                drop=require_mapping(drop, field="drop"),
                parcel=require_mapping(parcel, field="parcel"),
                pickup=_validate_pickup(pickup),
                delivery_proofs=(
                    require_mapping(delivery_proofs, field="delivery_proofs")
                    if delivery_proofs is not None
                    else None
                ),
                parcel_extra_params=(
                    require_mapping(
                        parcel_extra_params, field="parcel_extra_params"
                    )
                    if parcel_extra_params is not None
                    else None
                ),
            )
            return as_dict(
                await client.post_json("parcels", service=ALONOMIC, json=body)
            )

        return await run_with_client(instance, _call, require_ordering=True)

    @mcp.tool()
    async def alonomic_get_parcel(
        parcel_id: int,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Get one business parcel by id (read-only).

        Persian purpose: دریافت مشخصات یک مرسوله. Maps to ``GET
        /business-service/api/v1/parcels/{id}``.

        Args:
            parcel_id: Numeric id of the parcel.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            pid = validate_id(parcel_id, field="parcel_id")
            return as_dict(
                await client.get_json(f"parcels/{pid}", service=ALONOMIC)
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_update_parcel(
        parcel_id: int,
        drop: dict | None = None,
        parcel: dict | None = None,
        pickup: dict | None = None,
        delivery_proofs: dict | None = None,
        parcel_extra_params: dict | None = None,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Update a parcel before final send — WARNING: changes a real parcel.

        Persian purpose: ویرایش یک مرسوله پیش از ارسال نهایی. Requires Alonomic
        credentials AND ``enable_ordering=true`` (and ``read_only=false``);
        otherwise it returns ``{"error": "ordering_disabled", ...}`` without
        contacting the API. Maps to ``PUT
        /business-service/api/v1/parcels/{id}``. Only fields you pass are sent.

        Args:
            parcel_id: Numeric id of the parcel to update.
            drop: Optional updated drop-off object.
            parcel: Optional updated parcel details object.
            pickup: Optional updated pickup object.
            delivery_proofs: Optional updated ``{code, image, signature}``.
            parcel_extra_params: Optional ``{custom_field_1, custom_field_2}``.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            pid = validate_id(parcel_id, field="parcel_id")
            body = build_body(
                drop=(
                    require_mapping(drop, field="drop")
                    if drop is not None
                    else None
                ),
                parcel=(
                    require_mapping(parcel, field="parcel")
                    if parcel is not None
                    else None
                ),
                pickup=(_validate_pickup(pickup) if pickup is not None else None),
                delivery_proofs=(
                    require_mapping(delivery_proofs, field="delivery_proofs")
                    if delivery_proofs is not None
                    else None
                ),
                parcel_extra_params=(
                    require_mapping(
                        parcel_extra_params, field="parcel_extra_params"
                    )
                    if parcel_extra_params is not None
                    else None
                ),
            )
            return as_dict(
                await client.put_json(
                    f"parcels/{pid}", service=ALONOMIC, json=body
                )
            )

        return await run_with_client(instance, _call, require_ordering=True)

    @mcp.tool()
    async def alonomic_cancel_parcel(
        parcel_id: int,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Cancel a parcel before pickup — WARNING: changes a real parcel.

        Persian purpose: لغو یک مرسوله پیش از جمع‌آوری. Requires Alonomic
        credentials AND ``enable_ordering=true`` (and ``read_only=false``);
        otherwise it returns ``{"error": "ordering_disabled", ...}`` without
        contacting the API. Maps to ``DELETE
        /business-service/api/v1/parcels/{id}`` (HTTP 204 on success).

        Args:
            parcel_id: Numeric id of the parcel to cancel.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            pid = validate_id(parcel_id, field="parcel_id")
            result = await client.delete_json(f"parcels/{pid}", service=ALONOMIC)
            if result is None:
                return {"cancelled": True, "parcel_id": pid}
            return as_dict(result)

        return await run_with_client(instance, _call, require_ordering=True)

    @mcp.tool()
    async def alonomic_calc_parcel(
        drop: dict,
        parcel: dict,
        pickup: dict | None = None,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Estimate a parcel's price and dimensions (read-only).

        Persian purpose: محاسبه هزینه و ابعاد یک مرسوله. Does NOT create a
        parcel. Maps to ``POST /business-service/api/v1/parcels/calc``. The
        response includes ``id``, ``length``, ``width``, ``height``, ``worth``.

        Args:
            drop: Drop-off, ``{address: {province, city}}`` (route end).
            parcel: ``{size, value, weight, is_packaging_required?,
                is_label_required?}``.
            pickup: Optional ``{date_type, date, address: {province, city}}``.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            body = build_body(
                drop=require_mapping(drop, field="drop"),
                parcel=require_mapping(parcel, field="parcel"),
                pickup=(
                    _validate_pickup(pickup, require_address=False)
                    if pickup is not None
                    else None
                ),
            )
            return as_dict(
                await client.post_json(
                    "parcels/calc", service=ALONOMIC, json=body
                )
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_get_parcel_sizes(
        instance: str | None = None,
    ) -> dict[str, Any]:
        """List the standard parcel box sizes (read-only).

        Persian purpose: فهرست اندازه‌های استاندارد جعبه. Maps to ``GET
        /business-service/api/v1/parcels/size`` (12 box sizes with dimensions).

        Args:
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            return as_dict(await client.get_json("parcels/size", service=ALONOMIC))

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_get_saved_addresses(
        instance: str | None = None,
    ) -> dict[str, Any]:
        """List saved pickup addresses (read-only).

        Persian purpose: فهرست آدرس‌های پیکاپ ذخیره‌شده. Maps to ``GET
        /business-service/api/v1/pickup-saved-addresses``.

        Args:
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            return as_dict(
                await client.get_json(
                    "pickup-saved-addresses", service=ALONOMIC
                )
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_add_saved_address(
        title: str,
        lat: float,
        lng: float,
        address: str,
        person_name: str | None = None,
        person_phone: str | None = None,
        plate_number: str | None = None,
        unit_number: str | None = None,
        postal_code: str | None = None,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Save a new pickup address.

        Persian purpose: افزودن یک آدرس پیکاپ جدید. Maps to ``POST
        /business-service/api/v1/pickup-saved-addresses``. This manages your
        address book (not a delivery), so it is NOT gated by enable_ordering.

        Args:
            title: A label for the saved address.
            lat: Latitude (-90..90).
            lng: Longitude (-180..180).
            address: Free-text street address.
            person_name: Optional contact name at the address.
            person_phone: Optional contact phone.
            plate_number: Optional building plate number.
            unit_number: Optional unit number.
            postal_code: Optional postal code.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            body = prune(
                {
                    "title": validate_non_empty_string(title, field="title"),
                    "lat": validate_latitude(lat),
                    "lng": validate_longitude(lng),
                    "address": validate_non_empty_string(
                        address, field="address"
                    ),
                    "person_name": person_name,
                    "person_phone": person_phone,
                    "plate_number": plate_number,
                    "unit_number": unit_number,
                    "postal_code": postal_code,
                }
            )
            return as_dict(
                await client.post_json(
                    "pickup-saved-addresses", service=ALONOMIC, json=body
                )
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_delete_saved_address(
        address_id: int,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Delete a saved pickup address.

        Persian purpose: حذف یک آدرس پیکاپ ذخیره‌شده. Maps to ``DELETE
        /business-service/api/v1/pickup-saved-addresses/{id}`` (HTTP 204 on
        success). Manages the address book, so it is NOT gated by
        enable_ordering.

        Args:
            address_id: Numeric id of the saved address to delete.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            aid = validate_id(address_id, field="address_id")
            result = await client.delete_json(
                f"pickup-saved-addresses/{aid}", service=ALONOMIC
            )
            if result is None:
                return {"deleted": True, "address_id": aid}
            return as_dict(result)

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alonomic_parcel_statuses(
        instance: str | None = None,
    ) -> dict[str, Any]:
        """List Alonomic parcel status codes and Persian labels (static).

        Persian purpose: فهرست وضعیت‌های مرسوله و معنای فارسی آن‌ها. Returns a
        static map of status code -> Persian label. No request is sent.

        Args:
            instance: Accepted for symmetry; ignored (static data).
        """
        return {"statuses": dict(PARCEL_STATUSES)}


def _validate_pickup(pickup: Any, *, require_address: bool = True) -> dict:
    """Validate the ``pickup`` object's ``date_type`` (and presence of address).

    ``date_type`` must be 'same' or 'next' when present. For parcel creation an
    ``address`` block is expected; ``alonomic_calc_parcel`` allows omitting it.
    """
    mapping = require_mapping(pickup, field="pickup")
    if "date_type" in mapping and mapping["date_type"] is not None:
        mapping = dict(mapping)
        mapping["date_type"] = validate_date_type(mapping["date_type"])
    if require_address and not mapping.get("address"):
        raise GuardrailError("pickup.address must be provided.")
    return mapping
