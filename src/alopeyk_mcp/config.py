from __future__ import annotations

import os
from functools import lru_cache

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PRODUCTION_ONDEMAND_BASE_URL = "https://api.alopeyk.com/api/v2/"
SANDBOX_ONDEMAND_BASE_URL = "https://sandbox-api.alopeyk.com/api/v2/"
PRODUCTION_BUSINESS_BASE_URL = "https://api.alopeyk.com/business-service/api/v1/"
SANDBOX_BUSINESS_BASE_URL = "https://api.alopeyk.com/business-service/api/v1/"
PRODUCTION_TRACKING_URL = "https://tracking.alopeyk.com/"
SANDBOX_TRACKING_URL = "https://sandbox-tracking.alopeyk.com/"

ENVIRONMENTS = ("production", "sandbox")
DEFAULT_INSTANCE_NAME = "default"
_TRUE_VALUES = frozenset({"1", "true", "yes", "on", "y", "t"})


def _as_bool(value: str | None, *, default: bool = False) -> bool:
    """Parse a string env value into a bool, defaulting when unset."""
    if value is None:
        return default
    return value.strip().lower() in _TRUE_VALUES


def ondemand_base_for(environment: str) -> str:
    """Return the default On-Demand base URL for ``environment``."""
    if environment == "sandbox":
        return SANDBOX_ONDEMAND_BASE_URL
    return PRODUCTION_ONDEMAND_BASE_URL


def business_base_for(environment: str) -> str:
    """Return the default Alonomic business base URL for ``environment``."""
    if environment == "sandbox":
        return SANDBOX_BUSINESS_BASE_URL
    return PRODUCTION_BUSINESS_BASE_URL


def tracking_url_for(environment: str) -> str:
    """Return the default tracking base URL for ``environment``."""
    if environment == "sandbox":
        return SANDBOX_TRACKING_URL
    return PRODUCTION_TRACKING_URL


class InstanceConfig(BaseModel):
    """Connection settings for a single Alopeyk account/instance.

    On-Demand tools (prefix ``alopeyk_``) use :attr:`ondemand_base_url` and
    authenticate with the pre-issued :attr:`access_token`. Alonomic tools (prefix
    ``alonomic_``) use :attr:`business_base_url` and authenticate with an
    :attr:`email` + :attr:`password` login (exchanged for a cached token) or a
    pre-issued :attr:`alonomic_token`. Creating/modifying real deliveries or
    parcels is gated by :attr:`enable_ordering`, and :attr:`read_only` forces it
    off.

    When :attr:`ondemand_base_url` / :attr:`business_base_url` / :attr:`tracking_url`
    are left unset they are derived from :attr:`environment`.
    """

    environment: str = Field(
        default="production",
        description=(
            "Which Alopeyk environment to target: 'production' or 'sandbox'. "
            "Selects the default On-Demand base, business base, and tracking URL "
            "when those are not set explicitly."
        ),
    )
    ondemand_base_url: str | None = Field(
        default=None,
        description=(
            "Base URL for the Alopeyk On-Demand API (e.g. "
            "https://api.alopeyk.com/api/v2/). Derived from 'environment' when "
            "unset."
        ),
    )
    business_base_url: str | None = Field(
        default=None,
        description=(
            "Base URL for the Alonomic business API (e.g. "
            "https://api.alopeyk.com/business-service/api/v1/). Derived from "
            "'environment' when unset."
        ),
    )
    tracking_url: str | None = Field(
        default=None,
        description=(
            "Base URL for the order tracking web app (e.g. "
            "https://tracking.alopeyk.com/). Derived from 'environment' when "
            "unset. Used by the tracking_url helper as '<tracking>#/<token>'."
        ),
    )
    access_token: str | None = Field(
        default=None,
        description=(
            "Pre-issued On-Demand JWT, sent as 'Authorization: Bearer "
            "<access_token>' on On-Demand (/api/v2/) endpoints. Never logged or "
            "returned."
        ),
    )
    email: str | None = Field(
        default=None,
        description=(
            "Alonomic business account email, used with 'password' to log in and "
            "obtain a cached token for /business-service/ endpoints."
        ),
    )
    password: str | None = Field(
        default=None,
        description=(
            "Alonomic business account password, paired with 'email' for the "
            "login flow. Never logged or returned."
        ),
    )
    alonomic_token: str | None = Field(
        default=None,
        description=(
            "Pre-issued Alonomic business token, sent as 'Authorization: Bearer "
            "<alonomic_token>'. Takes precedence over the email/password login "
            "flow. Never logged or returned."
        ),
    )
    enable_ordering: bool = Field(
        default=False,
        description=(
            "Switch for order/parcel mutation tools (create/update/cancel/finish "
            "deliveries and parcels, plus loyalty product purchases). When false "
            "(the default) those tools refuse to run without calling the API. "
            "Forced off by read_only."
        ),
    )
    read_only: bool = Field(
        default=False,
        description=(
            "Master safety switch. When true, forces enable_ordering off "
            "regardless of its value."
        ),
    )
    verify_ssl: bool = Field(
        default=True,
        description="Whether to verify the TLS certificate of the API hosts.",
    )
    timeout: float = Field(
        default=30.0,
        description="Per-request timeout in seconds.",
    )

    @property
    def resolved_ondemand_base_url(self) -> str:
        """The effective On-Demand base URL (explicit or derived from env)."""
        return self.ondemand_base_url or ondemand_base_for(self.environment)

    @property
    def resolved_business_base_url(self) -> str:
        """The effective Alonomic business base URL (explicit or derived)."""
        return self.business_base_url or business_base_for(self.environment)

    @property
    def resolved_tracking_url(self) -> str:
        """The effective tracking base URL (explicit or derived from env)."""
        return self.tracking_url or tracking_url_for(self.environment)

    def ordering_allowed(self) -> bool:
        """Return the *effective* ordering permission (false when read_only)."""
        return self.enable_ordering and not self.read_only

    @property
    def has_ondemand_credentials(self) -> bool:
        """Whether On-Demand (/api/v2/) calls can be authenticated."""
        return bool(self.access_token)

    @property
    def has_alonomic_credentials(self) -> bool:
        """Whether Alonomic calls can be authenticated (token or email+pass)."""
        return bool(self.alonomic_token) or bool(self.email and self.password)


class Settings(BaseSettings):
    """Top-level settings, including the map of named Alopeyk instances."""

    model_config = SettingsConfigDict(
        env_prefix="ALOPEYK__",
        env_nested_delimiter="__",
        extra="ignore",
    )

    instances: dict[str, InstanceConfig] = Field(default_factory=dict)
    default_instance: str = Field(default=DEFAULT_INSTANCE_NAME)
    log_level: str = Field(default="INFO")

    def _ensure_shorthand_instance(self) -> None:
        """Synthesize a ``default`` instance from shorthand env vars if needed.

        The single-underscore ``ALOPEYK_*`` variables (e.g.
        ``ALOPEYK_ENVIRONMENT``, ``ALOPEYK_ACCESS_TOKEN``, ``ALOPEYK_EMAIL`` /
        ``ALOPEYK_PASSWORD``, ``ALOPEYK_ALONOMIC_TOKEN``,
        ``ALOPEYK_ENABLE_ORDERING``, ``ALOPEYK_READ_ONLY``, ...) provide a
        convenient single-instance setup. They only take effect when no instance
        of that name was configured via the nested form.
        """
        raw = {
            "environment": os.environ.get("ALOPEYK_ENVIRONMENT"),
            "ondemand_base_url": os.environ.get("ALOPEYK_ONDEMAND_BASE_URL"),
            "business_base_url": os.environ.get("ALOPEYK_BUSINESS_BASE_URL"),
            "tracking_url": os.environ.get("ALOPEYK_TRACKING_URL"),
            "access_token": os.environ.get("ALOPEYK_ACCESS_TOKEN"),
            "email": os.environ.get("ALOPEYK_EMAIL"),
            "password": os.environ.get("ALOPEYK_PASSWORD"),
            "alonomic_token": os.environ.get("ALOPEYK_ALONOMIC_TOKEN"),
            "enable_ordering": os.environ.get("ALOPEYK_ENABLE_ORDERING"),
            "read_only": os.environ.get("ALOPEYK_READ_ONLY"),
            "verify_ssl": os.environ.get("ALOPEYK_VERIFY_SSL"),
            "timeout": os.environ.get("ALOPEYK_TIMEOUT"),
        }

        if not any(value is not None for value in raw.values()):
            return

        name = self.default_instance or DEFAULT_INSTANCE_NAME
        if name in self.instances:
            return

        environment = (raw["environment"] or "production").strip().lower()
        if environment not in ENVIRONMENTS:
            environment = "production"

        kwargs: dict[str, object] = {
            "environment": environment,
            "ondemand_base_url": raw["ondemand_base_url"],
            "business_base_url": raw["business_base_url"],
            "tracking_url": raw["tracking_url"],
            "access_token": raw["access_token"],
            "email": raw["email"],
            "password": raw["password"],
            "alonomic_token": raw["alonomic_token"],
            "enable_ordering": _as_bool(raw["enable_ordering"]),
            "read_only": _as_bool(raw["read_only"]),
            "verify_ssl": _as_bool(raw["verify_ssl"], default=True),
        }
        if raw["timeout"] is not None:
            try:
                kwargs["timeout"] = float(raw["timeout"])
            except ValueError:
                pass

        self.instances[name] = InstanceConfig(**kwargs)

    def resolve(self, instance: str | None = None) -> InstanceConfig:
        """Return the :class:`InstanceConfig` for ``instance``.

        When ``instance`` is ``None`` the configured ``default_instance`` is
        used. Falls back to a credential-less default instance when nothing at
        all is configured, so the offline/static tools (docs, transport types,
        URL helpers) work out of the box. Raises :class:`ValueError` (listing the
        known instances) when a *named* instance is requested but not configured.
        """
        name = instance or self.default_instance
        if name in self.instances:
            return self.instances[name]

        if not self.instances and name == self.default_instance:
            return InstanceConfig()

        known = ", ".join(sorted(self.instances)) or "(none configured)"
        raise ValueError(
            f"Unknown Alopeyk instance '{name}'. "
            f"Known instances: {known}. "
            "Configure instances via "
            "ALOPEYK__INSTANCES__<NAME>__ACCESS_TOKEN (On-Demand) and/or "
            "__EMAIL + __PASSWORD (Alonomic), or the shorthand "
            "ALOPEYK_ACCESS_TOKEN / ALOPEYK_EMAIL+ALOPEYK_PASSWORD."
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached :class:`Settings` loaded from the environment."""
    settings = Settings()
    settings._ensure_shorthand_instance()
    return settings
