from __future__ import annotations

from typing import Any


def build_body(**fields: Any) -> dict[str, Any]:
    """Return a request body with ``None`` values removed."""
    return {key: value for key, value in fields.items() if value is not None}


def prune(value: dict[str, Any]) -> dict[str, Any]:
    """Return ``value`` with any ``None`` entries removed (one level deep)."""
    return {k: v for k, v in value.items() if v is not None}


def build_params(**fields: Any) -> dict[str, Any]:
    """Return query params with ``None`` values removed (bools as 0/1)."""
    params: dict[str, Any] = {}
    for key, value in fields.items():
        if value is None:
            continue
        if isinstance(value, bool):
            params[key] = 1 if value else 0
        else:
            params[key] = value
    return params


def as_dict(value: Any) -> dict[str, Any]:
    """Coerce a parsed JSON response into a dict.

    Most Alopeyk endpoints return JSON objects (often ``{status, ...}``); if a
    backend ever returns a list, scalar, or empty body, wrap it so callers always
    get a dict.
    """
    if isinstance(value, dict):
        return value
    if value is None:
        return {}
    return {"data": value}
