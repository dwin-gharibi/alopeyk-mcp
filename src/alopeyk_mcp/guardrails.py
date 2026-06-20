from __future__ import annotations

import re
from typing import Any

MAX_BATCH_ORDERS = 15
TRANSPORT_TYPES = ("motorbike", "motor_taxi", "cargo", "cargo_s", "car")

CITIES = (
    "tehran",
    "shemiranat",
    "rey",
    "karaj",
    "isfahan",
    "tabriz",
    "mashhad",
    "shiraz",
)

DATE_TYPES = ("same", "next")
PAYMENT_GATEWAYS = ("saman", "zarinpal")

_TOKEN_PATTERNS = (
    re.compile(r"(Bearer\s+)\S+", re.IGNORECASE),
    re.compile(r"(Token\s+)\S+", re.IGNORECASE),
    re.compile(
        r'("?(?:access_token|alonomic_token|refresh_token|token|api[_-]?key|'
        r'authorization|secret|password)"?\s*[:=]\s*"?)([^",}\s]+)',
        re.IGNORECASE,
    ),
)

_SENSITIVE_KEYS = frozenset(
    {
        "access_token",
        "alonomic_token",
        "token",
        "refresh_token",
        "authorization",
        "api_key",
        "apikey",
        "secret",
        "password",
    }
)

_REDACTED = "***REDACTED***"


class GuardrailError(ValueError):
    """Raised when an input fails validation before reaching the API."""


class OrderingDisabledError(Exception):
    """Raised when an order/parcel mutation tool runs on a non-ordering instance.

    Carries a structured refusal payload (see
    :data:`alopeyk_mcp.guardrails.ORDERING_DISABLED_PAYLOAD`) that tools return
    verbatim instead of contacting the API.
    """

ORDERING_DISABLED_PAYLOAD: dict[str, str] = {
    "error": "ordering_disabled",
    "message": (
        "Set enable_ordering=true (and read_only=false) to create/modify real "
        "deliveries/parcels."
    ),
}


def _ordering_allowed(config: Any) -> bool:
    """Effective ordering permission for ``config`` (false when read_only)."""
    allowed = getattr(config, "ordering_allowed", None)
    if callable(allowed):
        return bool(allowed())
    return bool(getattr(config, "enable_ordering", False)) and not bool(
        getattr(config, "read_only", False)
    )


def ensure_ordering_enabled(config: Any) -> None:
    """Raise :class:`OrderingDisabledError` unless ordering is *effectively* on.

    ``config`` is the resolved :class:`~alopeyk_mcp.config.InstanceConfig`.
    Mutation tools call this *before* doing anything else so that, when ordering
    is disabled (or ``read_only`` is set), no request is ever sent to Alopeyk.
    """
    if not _ordering_allowed(config):
        raise OrderingDisabledError(ORDERING_DISABLED_PAYLOAD["message"])


def redact_token(text: str) -> str:
    """Redact anything that looks like an auth token/password from ``text``."""
    redacted = text
    for pattern in _TOKEN_PATTERNS:
        redacted = pattern.sub(lambda m: m.group(1) + _REDACTED, redacted)
    return redacted


def redact_payload(value: Any) -> Any:
    """Recursively redact secrets from a JSON-like ``value``.

    Two rules are applied while walking dicts and lists:

    * any string value is passed through :func:`redact_token` so an inline
      ``Bearer <x>`` / ``password: <x>`` is scrubbed; and
    * the value under a sensitive key (``access_token``, ``password``, ...) is
      replaced wholesale, since a bare token value carries no recognizable
      pattern of its own.
    """
    if isinstance(value, str):
        return redact_token(value)
    if isinstance(value, dict):
        return {
            key: (
                _REDACTED
                if isinstance(key, str) and key.lower() in _SENSITIVE_KEYS
                else redact_payload(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_payload(item) for item in value]
    return value


def validate_non_empty_string(value: Any, *, field: str) -> str:
    """Validate that ``value`` is a non-empty string and return it stripped."""
    if not isinstance(value, str) or not value.strip():
        raise GuardrailError(f"{field} must be a non-empty string.")
    return value.strip()


def validate_latitude(value: Any, *, field: str = "lat") -> float:
    """Validate that ``value`` is a latitude in [-90, 90] and return it."""
    number = _as_finite_float(value, field=field)
    if not -90.0 <= number <= 90.0:
        raise GuardrailError(
            f"{field} must be a latitude between -90 and 90, got {value!r}."
        )
    return number


def validate_longitude(value: Any, *, field: str = "lng") -> float:
    """Validate that ``value`` is a longitude in [-180, 180] and return it."""
    number = _as_finite_float(value, field=field)
    if not -180.0 <= number <= 180.0:
        raise GuardrailError(
            f"{field} must be a longitude between -180 and 180, got {value!r}."
        )
    return number


def _as_finite_float(value: Any, *, field: str) -> float:
    """Coerce ``value`` to a finite float or raise :class:`GuardrailError`."""
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise GuardrailError(f"{field} must be a number, got {value!r}.") from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise GuardrailError(f"{field} must be a finite number.")
    return number


def validate_transport_type(value: Any) -> str:
    """Validate the transport_type string; warn (don't fail) on unknown values.

    Returns the normalized (lower-cased, stripped) string. Unknown types are
    *allowed* (Alopeyk occasionally adds new vehicle classes) but they must still
    be non-empty strings.
    """
    if not isinstance(value, str) or not value.strip():
        raise GuardrailError("transport_type must be a non-empty string.")
    return value.strip().lower()


def validate_date_type(value: Any, *, field: str = "date_type") -> str:
    """Validate that ``value`` is 'same' or 'next' and return it normalized."""
    if not isinstance(value, str):
        raise GuardrailError(f"{field} must be a string ('same' or 'next').")
    normalized = value.strip().lower()
    if normalized not in DATE_TYPES:
        raise GuardrailError(
            f"{field} must be one of {DATE_TYPES}, got {value!r}."
        )
    return normalized


def validate_payment_gateway(value: Any, *, field: str = "gateway") -> str:
    """Validate that ``value`` is a known payment gateway, normalized."""
    if not isinstance(value, str):
        raise GuardrailError(
            f"{field} must be one of {PAYMENT_GATEWAYS}, got {value!r}."
        )
    normalized = value.strip().lower()
    if normalized not in PAYMENT_GATEWAYS:
        raise GuardrailError(
            f"{field} must be one of {PAYMENT_GATEWAYS}, got {value!r}."
        )
    return normalized


def validate_id(value: Any, *, field: str, positive: bool = False) -> int:
    """Validate that ``value`` is a non-negative integer id and return it.

    Set ``positive=True`` to additionally reject zero.
    """
    if isinstance(value, bool):
        raise GuardrailError(f"{field} must be a numeric id, got {value!r}.")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise GuardrailError(
            f"{field} must be a numeric id, got {value!r}."
        ) from exc
    if number < 0:
        raise GuardrailError(f"{field} must be non-negative, got {value!r}.")
    if positive and number == 0:
        raise GuardrailError(f"{field} must be greater than zero, got {value!r}.")
    return number


def validate_addresses(value: Any, *, field: str = "addresses") -> list[dict]:
    """Validate an On-Demand addresses list and return it cleaned.

    Each entry must be a dict carrying numeric ``lat`` / ``lng`` (validated
    against coordinate ranges); a ``type`` (e.g. ``origin`` / ``destination``)
    is passed through if present. The list must contain at least two stops (one
    origin + one destination).
    """
    if not isinstance(value, list) or len(value) < 2:
        raise GuardrailError(
            f"{field} must be a list of at least 2 stops "
            "(one origin and one destination)."
        )
    cleaned: list[dict] = []
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            raise GuardrailError(
                f"{field}[{index}] must be an object with lat/lng."
            )
        lat = validate_latitude(entry.get("lat"), field=f"{field}[{index}].lat")
        lng = validate_longitude(entry.get("lng"), field=f"{field}[{index}].lng")
        out: dict[str, Any] = {"lat": lat, "lng": lng}
        if entry.get("type") is not None:
            out["type"] = validate_non_empty_string(
                entry.get("type"), field=f"{field}[{index}].type"
            )
        for key, val in entry.items():
            if key not in ("lat", "lng", "type"):
                out[key] = val
        cleaned.append(out)
    return cleaned


def validate_batch_orders(value: Any, *, field: str = "orders") -> list[dict]:
    """Validate the batch-price ``orders`` list (non-empty, <= 15 dicts)."""
    if not isinstance(value, list) or not value:
        raise GuardrailError(f"{field} must be a non-empty list of order objects.")
    if len(value) > MAX_BATCH_ORDERS:
        raise GuardrailError(
            f"{field} accepts at most {MAX_BATCH_ORDERS} orders, "
            f"got {len(value)}."
        )
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            raise GuardrailError(f"{field}[{index}] must be an order object.")
    return value


def require_mapping(value: Any, *, field: str) -> dict:
    """Validate that ``value`` is a non-empty mapping (dict) and return it."""
    if not isinstance(value, dict) or not value:
        raise GuardrailError(f"{field} must be a non-empty object.")
    return value
