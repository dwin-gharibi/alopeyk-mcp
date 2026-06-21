"""Tests for configuration loading and multi-instance resolution."""

from __future__ import annotations

import pytest

from alopeyk_mcp import config
from alopeyk_mcp.config import (
    PRODUCTION_BUSINESS_BASE_URL,
    PRODUCTION_ONDEMAND_BASE_URL,
    PRODUCTION_TRACKING_URL,
    SANDBOX_ONDEMAND_BASE_URL,
    SANDBOX_TRACKING_URL,
    InstanceConfig,
    Settings,
)


def test_instance_defaults() -> None:
    cfg = InstanceConfig()
    assert cfg.environment == "production"
    assert cfg.resolved_ondemand_base_url == PRODUCTION_ONDEMAND_BASE_URL
    assert cfg.resolved_business_base_url == PRODUCTION_BUSINESS_BASE_URL
    assert cfg.resolved_tracking_url == PRODUCTION_TRACKING_URL
    assert cfg.access_token is None
    assert cfg.email is None
    assert cfg.password is None
    assert cfg.alonomic_token is None
    assert cfg.enable_ordering is False
    assert cfg.read_only is False
    assert cfg.verify_ssl is True
    assert cfg.timeout == 30.0
    assert cfg.has_ondemand_credentials is False
    assert cfg.has_alonomic_credentials is False


def test_sandbox_environment_derives_bases() -> None:
    cfg = InstanceConfig(environment="sandbox")
    assert cfg.resolved_ondemand_base_url == SANDBOX_ONDEMAND_BASE_URL
    assert cfg.resolved_tracking_url == SANDBOX_TRACKING_URL


def test_explicit_base_overrides_environment() -> None:
    cfg = InstanceConfig(
        environment="sandbox",
        ondemand_base_url="https://proxy.example.com/api/v2/",
    )
    assert cfg.resolved_ondemand_base_url == "https://proxy.example.com/api/v2/"
    assert cfg.resolved_tracking_url == SANDBOX_TRACKING_URL


def test_has_credentials_helpers() -> None:
    assert InstanceConfig(access_token="t").has_ondemand_credentials is True
    assert InstanceConfig(access_token="t").has_alonomic_credentials is False
    assert (
        InstanceConfig(email="a@b.c", password="p").has_alonomic_credentials is True
    )
    assert InstanceConfig(alonomic_token="t").has_alonomic_credentials is True
    assert InstanceConfig(email="a@b.c").has_alonomic_credentials is False
    assert InstanceConfig(password="p").has_alonomic_credentials is False


def test_ordering_allowed_helper() -> None:
    assert InstanceConfig(enable_ordering=True).ordering_allowed() is True
    ro = InstanceConfig(enable_ordering=True, read_only=True)
    assert ro.enable_ordering is True
    assert ro.read_only is True
    assert ro.ordering_allowed() is False
    assert InstanceConfig().ordering_allowed() is False


def test_shorthand_synthesizes_default_instance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALOPEYK_ACCESS_TOKEN", "shorthand-jwt")
    monkeypatch.setenv("ALOPEYK_ENABLE_ORDERING", "true")
    config.get_settings.cache_clear()
    settings = config.get_settings()
    assert "default" in settings.instances
    cfg = settings.resolve()
    assert cfg.access_token == "shorthand-jwt"
    assert cfg.enable_ordering is True
    assert cfg.resolved_ondemand_base_url == PRODUCTION_ONDEMAND_BASE_URL


def test_shorthand_enable_ordering_parsing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for raw, expected in [
        ("true", True),
        ("1", True),
        ("yes", True),
        ("on", True),
        ("false", False),
        ("0", False),
        ("nope", False),
    ]:
        monkeypatch.setenv("ALOPEYK_ACCESS_TOKEN", "t")
        monkeypatch.setenv("ALOPEYK_ENABLE_ORDERING", raw)
        config.get_settings.cache_clear()
        settings = config.get_settings()
        assert settings.resolve().enable_ordering is expected, raw


def test_shorthand_all_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALOPEYK_ENVIRONMENT", "sandbox")
    monkeypatch.setenv("ALOPEYK_EMAIL", "ops@example.com")
    monkeypatch.setenv("ALOPEYK_PASSWORD", "secret")
    monkeypatch.setenv("ALOPEYK_ALONOMIC_TOKEN", "altok")
    monkeypatch.setenv("ALOPEYK_VERIFY_SSL", "false")
    monkeypatch.setenv("ALOPEYK_TIMEOUT", "12.5")
    config.get_settings.cache_clear()
    cfg = config.get_settings().resolve()
    assert cfg.environment == "sandbox"
    assert cfg.email == "ops@example.com"
    assert cfg.password == "secret"
    assert cfg.alonomic_token == "altok"
    assert cfg.verify_ssl is False
    assert cfg.timeout == 12.5
    assert cfg.has_alonomic_credentials is True
    assert cfg.resolved_ondemand_base_url == SANDBOX_ONDEMAND_BASE_URL


def test_shorthand_invalid_environment_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALOPEYK_ACCESS_TOKEN", "t")
    monkeypatch.setenv("ALOPEYK_ENVIRONMENT", "staging")
    config.get_settings.cache_clear()
    cfg = config.get_settings().resolve()
    assert cfg.environment == "production"


def test_shorthand_read_only_forces_ordering_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALOPEYK_ACCESS_TOKEN", "t")
    monkeypatch.setenv("ALOPEYK_ENABLE_ORDERING", "true")
    monkeypatch.setenv("ALOPEYK_READ_ONLY", "true")
    config.get_settings.cache_clear()
    cfg = config.get_settings().resolve()
    assert cfg.enable_ordering is True
    assert cfg.read_only is True
    assert cfg.ordering_allowed() is False


def test_nested_email_password_and_ordering(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALOPEYK__INSTANCES__BIZ__EMAIL", "biz@example.com")
    monkeypatch.setenv("ALOPEYK__INSTANCES__BIZ__PASSWORD", "biz-secret")
    monkeypatch.setenv("ALOPEYK__INSTANCES__BIZ__ENABLE_ORDERING", "true")
    monkeypatch.setenv("ALOPEYK__DEFAULT_INSTANCE", "biz")
    config.get_settings.cache_clear()
    cfg = config.get_settings().resolve()
    assert cfg.email == "biz@example.com"
    assert cfg.password == "biz-secret"
    assert cfg.has_alonomic_credentials is True
    assert cfg.ordering_allowed() is True


def test_nested_sandbox_instance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALOPEYK__INSTANCES__SBX__ENVIRONMENT", "sandbox")
    monkeypatch.setenv("ALOPEYK__INSTANCES__SBX__ACCESS_TOKEN", "t")
    config.get_settings.cache_clear()
    cfg = config.get_settings().resolve("sbx")
    assert cfg.environment == "sandbox"
    assert cfg.resolved_ondemand_base_url == SANDBOX_ONDEMAND_BASE_URL


def test_nested_read_only_instance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALOPEYK__INSTANCES__RO__ACCESS_TOKEN", "t")
    monkeypatch.setenv("ALOPEYK__INSTANCES__RO__READ_ONLY", "true")
    config.get_settings.cache_clear()
    cfg = config.get_settings().resolve("ro")
    assert cfg.read_only is True
    assert cfg.ordering_allowed() is False


def test_nested_instances_and_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALOPEYK__INSTANCES__BIZ__ACCESS_TOKEN", "biz-tok")
    monkeypatch.setenv("ALOPEYK__INSTANCES__BIZ__ENABLE_ORDERING", "true")
    monkeypatch.setenv("ALOPEYK__INSTANCES__VIEWER__ACCESS_TOKEN", "viewer-tok")
    monkeypatch.setenv("ALOPEYK__DEFAULT_INSTANCE", "biz")
    config.get_settings.cache_clear()
    settings = config.get_settings()

    assert settings.default_instance == "biz"
    assert set(settings.instances) == {"biz", "viewer"}

    biz = settings.resolve()
    assert biz.access_token == "biz-tok"
    assert biz.enable_ordering is True

    viewer = settings.resolve("viewer")
    assert viewer.access_token == "viewer-tok"
    assert viewer.enable_ordering is False


def test_nested_wins_over_shorthand(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALOPEYK_ACCESS_TOKEN", "shorthand")
    monkeypatch.setenv("ALOPEYK__INSTANCES__DEFAULT__ACCESS_TOKEN", "nested")
    config.get_settings.cache_clear()
    settings = config.get_settings()
    assert settings.resolve().access_token == "nested"


def test_resolve_unknown_instance_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALOPEYK__INSTANCES__BIZ__ACCESS_TOKEN", "t")
    config.get_settings.cache_clear()
    settings = config.get_settings()
    with pytest.raises(ValueError) as excinfo:
        settings.resolve("does-not-exist")
    assert "does-not-exist" in str(excinfo.value)
    assert "biz" in str(excinfo.value)


def test_resolve_with_no_config_returns_default() -> None:
    settings = Settings()
    cfg = settings.resolve()
    assert cfg.resolved_ondemand_base_url == PRODUCTION_ONDEMAND_BASE_URL
    assert cfg.access_token is None


def test_resolve_named_with_no_config_raises() -> None:
    settings = Settings()
    with pytest.raises(ValueError):
        settings.resolve("biz")
