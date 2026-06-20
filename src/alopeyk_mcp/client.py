from __future__ import annotations

import hashlib
from types import TracebackType
from typing import Any

import httpx

from .config import InstanceConfig
from .guardrails import redact_token

_TOKEN_CACHE: dict[tuple[str, str, str], str] = {}
ONDEMAND = "ondemand"
ALONOMIC = "alonomic"


def _clear_token_cache() -> None:
    """Clear the in-memory Alonomic login-token cache (used by tests)."""
    _TOKEN_CACHE.clear()


class AlopeykError(Exception):
    """Raised when an Alopeyk API request fails.

    Carries the HTTP status code and the parsed/raw error payload (with any
    secret-like values redacted) so tools can surface actionable messages
    without leaking credentials.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        payload: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


class AlopeykClient:
    """Thin async wrapper over :class:`httpx.AsyncClient` for one Alopeyk account.

    Routes calls to the On-Demand or Alonomic base depending on the ``service``
    argument, injects the right bearer token, raises :class:`AlopeykError` on any
    non-2xx response, and never logs or echoes the token or password.
    """

    def __init__(self, config: InstanceConfig) -> None:
        self._config = config
        self._ondemand_base = config.resolved_ondemand_base_url.rstrip("/")
        self._business_base = config.resolved_business_base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json; charset=utf-8",
                "X-Requested-With": "XMLHttpRequest",
            },
            timeout=config.timeout,
            verify=config.verify_ssl,
        )

    async def __aenter__(self) -> AlopeykClient:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Close the underlying HTTP connection pool."""
        await self._client.aclose()

    @property
    def has_ondemand_token(self) -> bool:
        """Whether On-Demand calls can be authenticated."""
        return self._config.has_ondemand_credentials

    @property
    def has_alonomic_token(self) -> bool:
        """Whether Alonomic calls can be authenticated (token or email+pass)."""
        return self._config.has_alonomic_credentials

    @property
    def alonomic_auth_method(self) -> str:
        """The Alonomic auth style: ``alonomic_token``, ``login``, or ``none``."""
        if self._config.alonomic_token:
            return "alonomic_token"
        if self._config.email and self._config.password:
            return "login"
        return "none"

    def _url(self, path: str, *, service: str) -> str:
        """Join ``path`` onto the On-Demand or Alonomic base URL."""
        base = self._business_base if service == ALONOMIC else self._ondemand_base
        return f"{base}/{path.lstrip('/')}"

    @property
    def _token_cache_key(self) -> tuple[str, str, str]:
        password = self._config.password or ""
        fingerprint = hashlib.sha256(password.encode()).hexdigest()
        return (self._business_base, self._config.email or "", fingerprint)

    async def _alonomic_token(self, *, force_refresh: bool = False) -> str | None:
        """Return the Alonomic bearer token, logging in if needed.

        Uses ``alonomic_token`` directly when set; otherwise exchanges
        ``email``+``password`` via the ``login`` endpoint and caches the result
        per instance. ``force_refresh`` re-runs the login (used on a 401).
        """
        if self._config.alonomic_token:
            return self._config.alonomic_token
        if not (self._config.email and self._config.password):
            return None

        key = self._token_cache_key
        if not force_refresh and key in _TOKEN_CACHE:
            return _TOKEN_CACHE[key]

        token = await self._login()
        _TOKEN_CACHE[key] = token
        return token

    async def _login(self) -> str:
        """Exchange email + password for an Alonomic token via ``POST login``."""
        url = self._url("login", service=ALONOMIC)
        body = {"email": self._config.email, "password": self._config.password}
        try:
            response = await self._client.post(url, json=body)
        except httpx.HTTPError as exc:
            raise AlopeykError(
                f"Alonomic login request failed: {redact_token(str(exc))}"
            ) from exc

        data = self._handle_response(response, "POST", "login")
        token = _extract_login_token(data)
        if not isinstance(token, str) or not token:
            raise AlopeykError(
                "Alonomic login did not return a token. Check email/password.",
                status_code=response.status_code,
            )
        return token

    async def login(self) -> bool:
        """Force the Alonomic email/password login and cache the token.

        Returns ``True`` when a token is obtained (or one is already pre-issued).
        Raises :class:`AlopeykError` if no Alonomic credentials are set or the
        login fails. The token value itself is never returned.
        """
        if self._config.alonomic_token:
            return True
        if not (self._config.email and self._config.password):
            raise AlopeykError(
                "Cannot log in to Alonomic: configure email + password (or a "
                "pre-issued alonomic_token) for this instance.",
                status_code=None,
            )
        token = await self._alonomic_token(force_refresh=True)
        return bool(token)

    def _ondemand_headers(self) -> dict[str, str]:
        """Bearer header for On-Demand calls (access_token JWT)."""
        if self._config.access_token:
            return {"Authorization": f"Bearer {self._config.access_token}"}
        return {}

    def _alonomic_headers(self, token: str | None) -> dict[str, str]:
        """Bearer header for Alonomic calls."""
        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        service: str,
        json: Any = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """Send one request and return parsed JSON / raise :class:`AlopeykError`."""
        if service == ALONOMIC:
            return await self._request_alonomic(
                method, path, json=json, params=params
            )
        return await self._request_ondemand(
            method, path, json=json, params=params
        )

    async def _request_ondemand(
        self,
        method: str,
        path: str,
        *,
        json: Any,
        params: dict[str, Any] | None,
    ) -> Any:
        """On-Demand request: requires a configured access_token."""
        if not self._config.has_ondemand_credentials:
            raise AlopeykError(
                "This On-Demand endpoint requires authentication, but no "
                "access_token is configured for this Alopeyk instance. Provide "
                "ALOPEYK_ACCESS_TOKEN or "
                "ALOPEYK__INSTANCES__<NAME>__ACCESS_TOKEN.",
                status_code=None,
            )
        return await self._send(
            method,
            path,
            service=ONDEMAND,
            headers=self._ondemand_headers(),
            json=json,
            params=params,
        )

    async def _request_alonomic(
        self,
        method: str,
        path: str,
        *,
        json: Any,
        params: dict[str, Any] | None,
    ) -> Any:
        """Alonomic request: logs in on demand and re-logins once on a 401."""
        if not self._config.has_alonomic_credentials:
            raise AlopeykError(
                "This Alonomic endpoint requires authentication, but no "
                "credentials are configured for this Alopeyk instance. Provide "
                "an email + password (or a pre-issued alonomic_token) via the "
                "ALOPEYK_EMAIL / ALOPEYK_PASSWORD (or ALOPEYK_ALONOMIC_TOKEN) "
                "environment variables.",
                status_code=None,
            )

        token = await self._alonomic_token()
        try:
            return await self._send(
                method,
                path,
                service=ALONOMIC,
                headers=self._alonomic_headers(token),
                json=json,
                params=params,
            )
        except AlopeykError as exc:
            relogin_possible = (
                exc.status_code == 401
                and not self._config.alonomic_token
                and self._config.email
                and self._config.password
            )
            if not relogin_possible:
                raise
            token = await self._alonomic_token(force_refresh=True)
            return await self._send(
                method,
                path,
                service=ALONOMIC,
                headers=self._alonomic_headers(token),
                json=json,
                params=params,
            )

    async def _send(
        self,
        method: str,
        path: str,
        *,
        service: str,
        headers: dict[str, str],
        json: Any,
        params: dict[str, Any] | None,
    ) -> Any:
        """Issue the HTTP request and hand off to :meth:`_handle_response`."""
        url = self._url(path, service=service)
        try:
            response = await self._client.request(
                method, url, json=json, params=params, headers=headers
            )
        except httpx.HTTPError as exc:
            raise AlopeykError(
                f"HTTP request to Alopeyk failed: {redact_token(str(exc))}"
            ) from exc
        return self._handle_response(response, method, path)

    def _handle_response(
        self, response: httpx.Response, method: str, path: str
    ) -> Any:
        """Return parsed JSON for a success, or raise a redacted AlopeykError."""
        if response.is_success:
            if not response.content:
                return None
            try:
                return response.json()
            except ValueError:
                return {"raw": response.text}

        _no_json = object()
        payload: Any = _no_json
        try:
            payload = response.json()
        except ValueError:
            payload = response.text or None

        detail = ""
        if payload is not _no_json and payload is not None:
            detail = f": {redact_token(str(payload))}"
        raise AlopeykError(
            f"Alopeyk API returned HTTP {response.status_code} "
            f"for {method} {path}{detail}",
            status_code=response.status_code,
            payload=None if payload is _no_json else payload,
        )

    async def get_json(
        self,
        path: str,
        *,
        service: str = ONDEMAND,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """GET ``path`` from the chosen service base and parse the JSON body."""
        return await self._request_json("GET", path, service=service, params=params)

    async def post_json(
        self,
        path: str,
        *,
        service: str = ONDEMAND,
        json: Any = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """POST to ``path`` on the chosen service base and parse the response."""
        return await self._request_json(
            "POST", path, service=service, json=json, params=params
        )

    async def put_json(
        self,
        path: str,
        *,
        service: str = ONDEMAND,
        json: Any = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """PUT to ``path`` on the chosen service base and parse the response."""
        return await self._request_json(
            "PUT", path, service=service, json=json, params=params
        )

    async def delete_json(
        self,
        path: str,
        *,
        service: str = ONDEMAND,
        json: Any = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """DELETE ``path`` on the chosen service base and parse the response."""
        return await self._request_json(
            "DELETE", path, service=service, json=json, params=params
        )


def _extract_login_token(data: Any) -> str | None:
    """Pull the token string out of various Alonomic login response shapes."""
    if not isinstance(data, dict):
        return None
    for key in ("token", "access_token"):
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
    inner = data.get("data")
    if isinstance(inner, dict):
        for key in ("token", "access_token"):
            value = inner.get(key)
            if isinstance(value, str) and value:
                return value
    return None
