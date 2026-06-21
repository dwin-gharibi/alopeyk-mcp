"""Shared pytest fixtures for alopeyk-mcp tests.

Tests run fully offline: all HTTP traffic to Alopeyk (both the On-Demand API and
the Alonomic business API, including the Alonomic email/password login) is mocked
with ``respx`` and no real credentials are required.

Tests must never depend on ambient ``ALOPEYK*`` environment variables, so the
``clean_env`` fixture (autouse) strips them and clears the cached settings before
and after every test. Helpers let individual tests configure exactly the
instances they need.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
import respx

from alopeyk_mcp import config

_ALOPEYK_PREFIXES = ("ALOPEYK__", "ALOPEYK_")

TEST_ONDEMAND_BASE = "https://api.alopeyk.test/api/v2/"
TEST_BUSINESS_BASE = "https://api.alopeyk.test/business-service/api/v1/"
TEST_TRACKING_URL = "https://tracking.alopeyk.test/"
TEST_TOKEN = "TESTTOKEN"


def _strip_alopeyk_env() -> None:
    for key in list(os.environ):
        if key.startswith(_ALOPEYK_PREFIXES):
            del os.environ[key]


@pytest.fixture(autouse=True)
def clean_env(request: pytest.FixtureRequest) -> Iterator[None]:
    """Remove ALOPEYK* env vars and reset cached settings around each test.

    Live tests (under ``tests/live/``) need real credentials supplied in the
    environment, so they are exempt from the env-stripping — only the settings
    cache is reset for them.
    """
    is_live = "live" in request.path.parts
    if not is_live:
        _strip_alopeyk_env()
    config.get_settings.cache_clear()
    yield
    config.get_settings.cache_clear()


@pytest.fixture
def set_instance(monkeypatch: pytest.MonkeyPatch):
    """Return a helper to configure a named instance via nested env vars."""

    def _set(
        name: str,
        *,
        environment: str | None = None,
        access_token: str | None = None,
        email: str | None = None,
        password: str | None = None,
        alonomic_token: str | None = None,
        ondemand_base_url: str = TEST_ONDEMAND_BASE,
        business_base_url: str = TEST_BUSINESS_BASE,
        tracking_url: str = TEST_TRACKING_URL,
        enable_ordering: bool | None = None,
        read_only: bool | None = None,
        default: bool = False,
    ) -> None:
        upper = name.upper()
        monkeypatch.setenv(
            f"ALOPEYK__INSTANCES__{upper}__ONDEMAND_BASE_URL", ondemand_base_url
        )
        monkeypatch.setenv(
            f"ALOPEYK__INSTANCES__{upper}__BUSINESS_BASE_URL", business_base_url
        )
        monkeypatch.setenv(
            f"ALOPEYK__INSTANCES__{upper}__TRACKING_URL", tracking_url
        )
        if environment is not None:
            monkeypatch.setenv(
                f"ALOPEYK__INSTANCES__{upper}__ENVIRONMENT", environment
            )
        if access_token is not None:
            monkeypatch.setenv(
                f"ALOPEYK__INSTANCES__{upper}__ACCESS_TOKEN", access_token
            )
        if email is not None:
            monkeypatch.setenv(f"ALOPEYK__INSTANCES__{upper}__EMAIL", email)
        if password is not None:
            monkeypatch.setenv(f"ALOPEYK__INSTANCES__{upper}__PASSWORD", password)
        if alonomic_token is not None:
            monkeypatch.setenv(
                f"ALOPEYK__INSTANCES__{upper}__ALONOMIC_TOKEN", alonomic_token
            )

        def _flag(field: str, value: bool | None) -> None:
            if value is not None:
                monkeypatch.setenv(
                    f"ALOPEYK__INSTANCES__{upper}__{field}",
                    "true" if value else "false",
                )

        _flag("ENABLE_ORDERING", enable_ordering)
        _flag("READ_ONLY", read_only)
        if default:
            monkeypatch.setenv("ALOPEYK__DEFAULT_INSTANCE", name)
        config.get_settings.cache_clear()

    return _set


@pytest.fixture
def default_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Configure a single ``default`` instance with creds (shorthand form)."""
    monkeypatch.setenv("ALOPEYK_ONDEMAND_BASE_URL", TEST_ONDEMAND_BASE)
    monkeypatch.setenv("ALOPEYK_BUSINESS_BASE_URL", TEST_BUSINESS_BASE)
    monkeypatch.setenv("ALOPEYK_TRACKING_URL", TEST_TRACKING_URL)
    monkeypatch.setenv("ALOPEYK_ACCESS_TOKEN", TEST_TOKEN)
    config.get_settings.cache_clear()


@pytest.fixture
def respx_mock() -> Iterator[respx.MockRouter]:
    """Provide a ``respx`` router so tests can mock Alopeyk HTTP responses."""
    with respx.mock(assert_all_called=False) as router:
        yield router


@pytest.fixture
def server(default_env: None):
    """Build a FastMCP server bound to the default test instance."""
    from alopeyk_mcp.server import build_server

    return build_server()


def structured(result) -> dict:
    """Extract the structured dict from a FastMCP ``call_tool`` result.

    FastMCP returns a ``(content, structured)`` tuple from ``call_tool`` (newer
    versions) or the structured content directly (older versions).
    """
    if isinstance(result, tuple):
        return result[1]
    return result
