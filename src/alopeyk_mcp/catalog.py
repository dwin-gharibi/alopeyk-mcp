from __future__ import annotations
from typing import TypedDict

DOCS_BASE_URL = "https://docs.alopeyk.com"
ONDEMAND_BASE_URL = "https://api.alopeyk.com/api/v2/"
BUSINESS_BASE_URL = "https://api.alopeyk.com/business-service/api/v1/"
TRACKING_URL = "https://tracking.alopeyk.com/"


class ToolDoc(TypedDict):
    """Documentation metadata for a single tool."""

    name: str
    method: str
    service: str
    endpoint: str
    summary: str
    persian: str
    auth: bool
    ordering: bool


SERVICE: dict[str, object] = {
    "name": "Alopeyk",
    "persian_name": "الوپیک",
    "kind": "on-demand delivery & logistics",
    "country": "Iran",
    "website": "https://alopeyk.com",
    "description": (
        "Alopeyk (الوپیک) is an Iranian on-demand delivery and logistics "
        "company. This MCP server wraps its TWO API services: the consumer "
        "On-Demand API (/api/v2/, JWT Bearer) — addresses, pricing, orders, "
        "config/profile, coupons, loyalty, and URL helpers (prefix 'alopeyk_'); "
        "and the Alonomic (الونومیک) business API (/business-service/api/v1/, "
        "email/password login) — parcels, pickup days, saved addresses, and box "
        "sizes (prefix 'alonomic_'). Both services always send the header "
        "'X-Requested-With: XMLHttpRequest'. Creating or modifying real "
        "deliveries/parcels (and buying loyalty products) is gated by a "
        "per-instance enable_ordering flag, and a master read_only flag forces "
        "it off (both default off). This is an unofficial, community-built "
        "integration."
    ),
    "ondemand_base_url": ONDEMAND_BASE_URL,
    "business_base_url": BUSINESS_BASE_URL,
    "tracking_url": TRACKING_URL,
    "docs_url": DOCS_BASE_URL,
    "auth": (
        "On-Demand uses a pre-issued JWT (Authorization: Bearer <access_token>); "
        "Alonomic uses an email/password login (POST login -> token, cached) or "
        "a pre-issued alonomic_token. Both always send "
        "X-Requested-With: XMLHttpRequest."
    ),
}

_OD = "ondemand"
_AL = "alonomic"
_LOCAL = "local"


def _doc(
    name: str,
    method: str,
    service: str,
    endpoint: str,
    summary: str,
    persian: str,
    *,
    auth: bool = False,
    ordering: bool = False,
) -> ToolDoc:
    return {
        "name": name,
        "method": method,
        "service": service,
        "endpoint": endpoint,
        "summary": summary,
        "persian": persian,
        "auth": auth,
        "ordering": ordering,
    }


TOOLS: list[ToolDoc] = [
    _doc(
        "alopeyk_get_address",
        "GET",
        _OD,
        "locations?latlng=<lat>,<lng>",
        "Reverse-geocode a lat/lng to an address.",
        "تبدیل مختصات به آدرس",
        auth=True,
    ),
    _doc(
        "alopeyk_location_suggestion",
        "GET",
        _OD,
        "locations?input=<q>&location=<latlng?>",
        "Autocomplete address suggestions for a query.",
        "پیشنهاد آدرس",
        auth=True,
    ),
    _doc(
        "alopeyk_get_price",
        "POST",
        _OD,
        "orders/price/calc",
        "Calculate the price for a delivery between stops.",
        "محاسبه قیمت سفارش",
        auth=True,
    ),
    _doc(
        "alopeyk_get_batch_price",
        "POST",
        _OD,
        "orders/batch-price",
        "Calculate prices for up to 15 orders at once.",
        "محاسبه قیمت گروهی",
        auth=True,
    ),
    _doc(
        "alopeyk_create_order",
        "POST",
        _OD,
        "orders",
        "Create a REAL delivery order (gated by enable_ordering).",
        "ثبت سفارش",
        auth=True,
        ordering=True,
    ),
    _doc(
        "alopeyk_get_order",
        "GET",
        _OD,
        "orders/{id}?columns=*,addresses,screenshot,progress,courier_info,...",
        "Get one order with rich columns (status, courier, ETA).",
        "مشخصات سفارش",
        auth=True,
    ),
    _doc(
        "alopeyk_cancel_order",
        "GET",
        _OD,
        "orders/{id}/cancel?comment=<c>",
        "Cancel an order (gated by enable_ordering).",
        "لغو سفارش",
        auth=True,
        ordering=True,
    ),
    _doc(
        "alopeyk_finish_order",
        "POST",
        _OD,
        "orders/{id}/finish",
        "Finish/close an order, optionally rating (gated by enable_ordering).",
        "اتمام سفارش",
        auth=True,
        ordering=True,
    ),
    _doc(
        "alopeyk_get_config",
        "GET",
        _OD,
        "config",
        "Get the On-Demand service configuration.",
        "تنظیمات سرویس",
        auth=True,
    ),
    _doc(
        "alopeyk_get_profile",
        "GET",
        _OD,
        "show-profile?columns=*,credit",
        "Get the authenticated user's profile and credit.",
        "پروفایل کاربر",
        auth=True,
    ),
    _doc(
        "alopeyk_validate_coupon",
        "POST",
        _OD,
        "coupons",
        "Validate a discount coupon code.",
        "بررسی کد تخفیف",
        auth=True,
    ),
    _doc(
        "alopeyk_loyalty_products",
        "GET",
        _OD,
        "loyalty/customer/products/{id?}",
        "List loyalty products, or buy one (buy gated by enable_ordering).",
        "محصولات وفاداری",
        auth=True,
    ),
    _doc(
        "alopeyk_tracking_url",
        "-",
        _LOCAL,
        "(local) <tracking>#/<token>",
        "Build the public tracking URL for an order token.",
        "لینک رهگیری",
    ),
    _doc(
        "alopeyk_print_invoice_url",
        "-",
        _LOCAL,
        "(local)",
        "Build the printable invoice URL for an order.",
        "لینک فاکتور",
    ),
    _doc(
        "alopeyk_payment_route",
        "-",
        _LOCAL,
        "(local)",
        "Build a wallet top-up payment route (saman|zarinpal).",
        "مسیر پرداخت",
    ),
    _doc(
        "alopeyk_transport_types",
        "-",
        _LOCAL,
        "(local)",
        "List the available transport (vehicle) types.",
        "انواع وسیله نقلیه",
    ),
    _doc(
        "alopeyk_cities",
        "-",
        _LOCAL,
        "(local)",
        "List the cities served by Alopeyk On-Demand.",
        "شهرهای تحت پوشش",
    ),
    _doc(
        "alonomic_login",
        "POST",
        _AL,
        "login",
        "Log in to Alonomic (email/password) and cache the token.",
        "ورود به الونومیک",
        auth=True,
    ),
    _doc(
        "alonomic_get_me",
        "GET",
        _AL,
        "me",
        "Get the Alonomic business account profile and credit.",
        "حساب کاربری الونومیک",
        auth=True,
    ),
    _doc(
        "alonomic_get_days",
        "GET",
        _AL,
        "days",
        "Get today/tomorrow working pickup days.",
        "روزهای کاری",
        auth=True,
    ),
    _doc(
        "alonomic_get_days_index",
        "GET",
        _AL,
        "days/index",
        "Get the next 7 days with same/next availability.",
        "تقویم روزهای ارسال",
        auth=True,
    ),
    _doc(
        "alonomic_create_parcel",
        "POST",
        _AL,
        "parcels",
        "Create a REAL business parcel (gated by enable_ordering).",
        "ثبت مرسوله",
        auth=True,
        ordering=True,
    ),
    _doc(
        "alonomic_get_parcel",
        "GET",
        _AL,
        "parcels/{id}",
        "Get one business parcel by id.",
        "مشخصات مرسوله",
        auth=True,
    ),
    _doc(
        "alonomic_update_parcel",
        "PUT",
        _AL,
        "parcels/{id}",
        "Update a parcel before final send (gated by enable_ordering).",
        "ویرایش مرسوله",
        auth=True,
        ordering=True,
    ),
    _doc(
        "alonomic_cancel_parcel",
        "DELETE",
        _AL,
        "parcels/{id}",
        "Cancel a parcel before pickup (gated by enable_ordering).",
        "لغو مرسوله",
        auth=True,
        ordering=True,
    ),
    _doc(
        "alonomic_calc_parcel",
        "POST",
        _AL,
        "parcels/calc",
        "Estimate a parcel's price/dimensions by size/value/route.",
        "محاسبه هزینه مرسوله",
        auth=True,
    ),
    _doc(
        "alonomic_get_parcel_sizes",
        "GET",
        _AL,
        "parcels/size",
        "List the 12 standard parcel box sizes.",
        "اندازه‌های جعبه",
        auth=True,
    ),
    _doc(
        "alonomic_get_saved_addresses",
        "GET",
        _AL,
        "pickup-saved-addresses",
        "List saved pickup addresses.",
        "آدرس‌های ذخیره‌شده",
        auth=True,
    ),
    _doc(
        "alonomic_add_saved_address",
        "POST",
        _AL,
        "pickup-saved-addresses",
        "Save a new pickup address.",
        "افزودن آدرس",
        auth=True,
    ),
    _doc(
        "alonomic_delete_saved_address",
        "DELETE",
        _AL,
        "pickup-saved-addresses/{id}",
        "Delete a saved pickup address.",
        "حذف آدرس",
        auth=True,
    ),
    _doc(
        "alonomic_parcel_statuses",
        "-",
        _LOCAL,
        "(local)",
        "List the Alonomic parcel status codes and their Persian labels.",
        "وضعیت‌های مرسوله",
    ),
    _doc(
        "healthcheck",
        "GET",
        _OD,
        "config",
        "Check Alopeyk reachability via a lightweight On-Demand call.",
        "بررسی در دسترس بودن",
    ),
    _doc(
        "list_instances",
        "-",
        _LOCAL,
        "(local)",
        "List configured instances (env, base URLs, flags, which creds set) — "
        "never credential values.",
        "فهرست نمونه‌های پیکربندی‌شده",
    ),
    _doc(
        "alopeyk_docs",
        "-",
        _LOCAL,
        "(local)",
        "Return offline docs about both Alopeyk services and these tools.",
        "راهنمای ابزارها",
    ),
]


def tool_by_name(name: str) -> ToolDoc | None:
    """Return the :class:`ToolDoc` for ``name`` or ``None`` if unknown."""
    for tool in TOOLS:
        if tool["name"] == name:
            return tool
    return None
