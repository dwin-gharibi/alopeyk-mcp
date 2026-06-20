from __future__ import annotations
from typing import Any
from mcp.server.fastmcp import FastMCP

from ..client import ONDEMAND, AlopeykClient
from ..config import get_settings
from ._base import run_with_client
from ._exec import as_dict


def register(mcp: FastMCP) -> None:
    """Register the common meta tools on ``mcp``."""

    @mcp.tool()
    async def healthcheck(instance: str | None = None) -> dict[str, Any]:
        """Check that Alopeyk is reachable via a lightweight On-Demand call.

        Persian purpose: بررسی در دسترس بودن الوپیک. Calls the On-Demand
        ``GET /api/v2/config`` endpoint and reports whether the API responded.
        Requires an access_token (config is an authenticated endpoint). Returns
        ``{reachable: true}`` on success or a structured error otherwise.

        Args:
            instance: Name of the configured Alopeyk instance. Defaults to the
                configured default instance when omitted.
        """

        async def _call(client: AlopeykClient) -> dict[str, Any]:
            data = await client.get_json("config", service=ONDEMAND)
            result: dict[str, Any] = {"reachable": True}
            payload = as_dict(data)
            if isinstance(payload.get("status"), (str, int, bool)):
                result["status"] = payload["status"]
            return result

        return await run_with_client(instance, _call)

    @mcp.tool()
    async def list_instances() -> dict[str, Any]:
        """List the configured Alopeyk instances (no secrets).

        Persian purpose: فهرست نمونه‌های پیکربندی‌شده. Useful for discovering
        which ``instance`` values the other tools accept, which environment each
        targets, and which credentials/flags are set. Credential values
        (access_token, email, password, alonomic_token) are NEVER returned —
        only booleans saying whether they are configured.

        Returns:
            ``{default_instance, instances: [{name, environment,
            ondemand_base_url, business_base_url, tracking_url,
            has_ondemand_credentials, has_alonomic_credentials,
            alonomic_auth_method, enable_ordering, read_only, ordering_allowed,
            verify_ssl}]}``.
        """
        settings = get_settings()
        instances = []
        for name, cfg in sorted(settings.instances.items()):
            if cfg.alonomic_token:
                alonomic_auth = "alonomic_token"
            elif cfg.email and cfg.password:
                alonomic_auth = "login"
            else:
                alonomic_auth = "none"
            instances.append(
                {
                    "name": name,
                    "environment": cfg.environment,
                    "ondemand_base_url": cfg.resolved_ondemand_base_url,
                    "business_base_url": cfg.resolved_business_base_url,
                    "tracking_url": cfg.resolved_tracking_url,
                    "has_ondemand_credentials": cfg.has_ondemand_credentials,
                    "has_alonomic_credentials": cfg.has_alonomic_credentials,
                    "alonomic_auth_method": alonomic_auth,
                    "enable_ordering": cfg.enable_ordering,
                    "read_only": cfg.read_only,
                    "ordering_allowed": cfg.ordering_allowed(),
                    "verify_ssl": cfg.verify_ssl,
                }
            )
        return {
            "default_instance": settings.default_instance,
            "instances": instances,
        }
