"""Tests for shared helpers: _exec shaping and guardrail validators/redaction."""

from __future__ import annotations

import pytest

from alopeyk_mcp.guardrails import (
    GuardrailError,
    redact_payload,
    redact_token,
    require_mapping,
    validate_addresses,
    validate_batch_orders,
    validate_date_type,
    validate_id,
    validate_latitude,
    validate_longitude,
    validate_non_empty_string,
    validate_payment_gateway,
    validate_transport_type,
)
from alopeyk_mcp.tools._exec import as_dict, build_body, build_params, prune


def test_build_body_drops_none() -> None:
    assert build_body(a=1, b=None, c="x") == {"a": 1, "c": "x"}


def test_prune_drops_none() -> None:
    assert prune({"a": 1, "b": None, "c": 0}) == {"a": 1, "c": 0}


def test_build_params_drops_none_and_bools_to_int() -> None:
    assert build_params(a=1, b=None, has_return=True, cashed=False) == {
        "a": 1,
        "has_return": 1,
        "cashed": 0,
    }


def test_as_dict_wraps_non_dict() -> None:
    assert as_dict({"x": 1}) == {"x": 1}
    assert as_dict(None) == {}
    assert as_dict([1, 2]) == {"data": [1, 2]}


def test_validate_latitude() -> None:
    assert validate_latitude(35.7) == 35.7
    assert validate_latitude("51.4", field="lat") == 51.4
    for bad in (91, -91, "abc", float("inf")):
        with pytest.raises(GuardrailError):
            validate_latitude(bad)


def test_validate_longitude() -> None:
    assert validate_longitude(51.4) == 51.4
    for bad in (181, -181, "x", float("nan")):
        with pytest.raises(GuardrailError):
            validate_longitude(bad)


def test_validate_transport_type_normalizes_and_allows_unknown() -> None:
    assert validate_transport_type(" Motorbike ") == "motorbike"
    assert validate_transport_type("hyperloop") == "hyperloop"
    for bad in ("", "   ", 123, None):
        with pytest.raises(GuardrailError):
            validate_transport_type(bad)


def test_validate_date_type() -> None:
    assert validate_date_type("same") == "same"
    assert validate_date_type(" NEXT ") == "next"
    for bad in ("later", 1, None):
        with pytest.raises(GuardrailError):
            validate_date_type(bad)


def test_validate_payment_gateway() -> None:
    assert validate_payment_gateway("saman") == "saman"
    assert validate_payment_gateway(" Zarinpal ") == "zarinpal"
    for bad in ("paypal", 1, None):
        with pytest.raises(GuardrailError):
            validate_payment_gateway(bad)


def test_validate_id() -> None:
    assert validate_id(5, field="id") == 5
    assert validate_id("7", field="id") == 7
    assert validate_id(0, field="id") == 0
    for bad in (-1, "x", True, None):
        with pytest.raises(GuardrailError):
            validate_id(bad, field="id")


def test_validate_id_positive_rejects_zero() -> None:
    assert validate_id(3, field="amount", positive=True) == 3
    with pytest.raises(GuardrailError):
        validate_id(0, field="amount", positive=True)


def test_validate_non_empty_string() -> None:
    assert validate_non_empty_string(" addr ", field="address") == "addr"
    for bad in ("", "   ", 123, None):
        with pytest.raises(GuardrailError):
            validate_non_empty_string(bad, field="address")


def test_validate_addresses_ok() -> None:
    cleaned = validate_addresses(
        [
            {"type": "origin", "lat": 35.7, "lng": 51.4, "address": "A"},
            {"type": "destination", "lat": 35.8, "lng": 51.5},
        ]
    )
    assert len(cleaned) == 2
    assert cleaned[0]["type"] == "origin"
    assert cleaned[0]["lat"] == 35.7
    assert cleaned[0]["address"] == "A"


def test_validate_addresses_bad() -> None:
    with pytest.raises(GuardrailError):
        validate_addresses([{"lat": 1, "lng": 2}])
    with pytest.raises(GuardrailError):
        validate_addresses("nope")
    with pytest.raises(GuardrailError):
        validate_addresses([{"lat": 999, "lng": 2}, {"lat": 1, "lng": 2}])
    with pytest.raises(GuardrailError):
        validate_addresses(["x", {"lat": 1, "lng": 2}])


def test_validate_batch_orders() -> None:
    assert validate_batch_orders([{"a": 1}, {"b": 2}]) == [{"a": 1}, {"b": 2}]
    with pytest.raises(GuardrailError):
        validate_batch_orders([])
    with pytest.raises(GuardrailError):
        validate_batch_orders("nope")
    with pytest.raises(GuardrailError):
        validate_batch_orders([{"x": 1}] * 16)
    with pytest.raises(GuardrailError):
        validate_batch_orders([{"x": 1}, "y"])


def test_require_mapping() -> None:
    assert require_mapping({"a": 1}, field="drop") == {"a": 1}
    for bad in ({}, None, [], "x"):
        with pytest.raises(GuardrailError):
            require_mapping(bad, field="drop")


def test_redact_token_bearer() -> None:
    out = redact_token("Authorization: Bearer abc.def.ghi failed")
    assert "abc.def.ghi" not in out
    assert "REDACTED" in out


def test_redact_token_keyvalue() -> None:
    out = redact_token('{"access_token": "supersecret"}')
    assert "supersecret" not in out


def test_redact_token_password_and_alonomic_token() -> None:
    out = redact_token("password=hunter2 alonomic_token=LEAKED")
    assert "hunter2" not in out
    assert "LEAKED" not in out
    assert "REDACTED" in out


def test_redact_payload_recursive() -> None:
    payload = {
        "access_token": "secret1",
        "nested": {"authorization": "Bearer secret2", "ok": "value"},
        "list": [{"password": "secret3"}, "plain Bearer secret4"],
    }
    red = redact_payload(payload)
    flat = repr(red)
    assert "secret1" not in flat
    assert "secret2" not in flat
    assert "secret3" not in flat
    assert "secret4" not in flat
    assert "value" in flat
