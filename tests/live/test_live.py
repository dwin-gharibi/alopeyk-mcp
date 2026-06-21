from __future__ import annotations
import os
import pytest
from alopeyk_mcp.server import build_server
from ..conftest import structured

pytestmark = pytest.mark.skipif(
    os.environ.get("ALOPEYK_LIVE") != "1",
    reason="set ALOPEYK_LIVE=1 to run live tests against the real Alopeyk API",
)

_HAS_ONDEMAND = bool(os.environ.get("ALOPEYK_ACCESS_TOKEN"))
_HAS_ALONOMIC = bool(
    (os.environ.get("ALOPEYK_EMAIL") and os.environ.get("ALOPEYK_PASSWORD"))
    or os.environ.get("ALOPEYK_ALONOMIC_TOKEN")
)


async def _call(name: str, args: dict) -> dict:
    return structured(await build_server().call_tool(name, args))


async def test_live_transport_types() -> None:
    result = await _call("alopeyk_transport_types", {})
    assert "motorbike" in result["transport_types"]


@pytest.mark.skipif(not _HAS_ONDEMAND, reason="requires ALOPEYK_ACCESS_TOKEN")
async def test_live_get_config() -> None:
    result = await _call("alopeyk_get_config", {})
    assert "error" not in result, result


@pytest.mark.skipif(not _HAS_ONDEMAND, reason="requires ALOPEYK_ACCESS_TOKEN")
async def test_live_healthcheck() -> None:
    result = await _call("healthcheck", {})
    assert result.get("reachable") is True, result


@pytest.mark.skipif(not _HAS_ONDEMAND, reason="requires ALOPEYK_ACCESS_TOKEN")
async def test_live_get_profile() -> None:
    result = await _call("alopeyk_get_profile", {})
    assert "error" not in result, result


@pytest.mark.skipif(not _HAS_ALONOMIC, reason="requires Alonomic credentials")
async def test_live_alonomic_get_me() -> None:
    result = await _call("alonomic_get_me", {})
    assert "error" not in result, result


@pytest.mark.skipif(not _HAS_ALONOMIC, reason="requires Alonomic credentials")
async def test_live_alonomic_parcel_sizes() -> None:
    result = await _call("alonomic_get_parcel_sizes", {})
    assert "error" not in result, result
