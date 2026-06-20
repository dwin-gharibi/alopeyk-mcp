from __future__ import annotations
from typing import Any

from mcp.server.fastmcp import FastMCP

from ..client import ONDEMAND, AlopeykClient
from ..guardrails import (
    validate_latitude,
    validate_longitude,
    validate_non_empty_string,
)
from ._base import run_with_client
from ._exec import as_dict, build_params


def register(mcp: FastMCP) -> None:
    """Register the On-Demand location tools on ``mcp``."""

    @mcp.tool()
    async def alopeyk_get_address(
        lat: float,
        lng: float,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Reverse-geocode a coordinate to a human-readable address.

        Persian purpose: تبدیل مختصات جغرافیایی به آدرس. On-Demand, requires an
        access_token. Maps to ``GET /api/v2/locations?latlng=<lat>,<lng>``.

        Args:
            lat: Latitude (-90..90).
            lng: Longitude (-180..180).
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            la = validate_latitude(lat)
            ln = validate_longitude(lng)
            params = build_params(latlng=f"{la},{ln}")
            return as_dict(
                await client.get_json(
                    "locations", service=ONDEMAND, params=params
                )
            )

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def alopeyk_location_suggestion(
        input: str,
        latlng: str | None = None,
        instance: str | None = None,
    ) -> dict[str, Any]:
        """Autocomplete address suggestions for a free-text query.

        Persian purpose: پیشنهاد آدرس بر اساس متن جست‌وجو. On-Demand, requires an
        access_token. Maps to ``GET
        /api/v2/locations?input=<query>&location=<latlng?>``.

        Args:
            input: The partial address / place name to search for.
            latlng: Optional "lat,lng" bias to rank nearby results first.
            instance: Configured instance to use (default when omitted).
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            query = validate_non_empty_string(input, field="input")
            location = (
                validate_non_empty_string(latlng, field="latlng")
                if latlng is not None
                else None
            )
            params = build_params(input=query, location=location)
            return as_dict(
                await client.get_json(
                    "locations", service=ONDEMAND, params=params
                )
            )

        return await run_with_client(instance, _call)
