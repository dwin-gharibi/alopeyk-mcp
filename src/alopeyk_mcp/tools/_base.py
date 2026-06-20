from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from ..client import AlopeykClient, AlopeykError
from ..config import get_settings
from ..guardrails import (
    ORDERING_DISABLED_PAYLOAD,
    GuardrailError,
    OrderingDisabledError,
    redact_payload,
    redact_token,
)


async def run_with_client(
    instance: str | None,
    func: Callable[[AlopeykClient], Awaitable[Any]],
    *,
    require_ordering: bool = False,
) -> Any:
    """Resolve ``instance``, run ``func`` with a client, and shape errors.

    Returns either the value produced by ``func`` or an
    ``{"error": ..., "error_type": ...}`` dict. The instance is resolved from
    configuration; configuration/validation problems are reported without ever
    contacting the network.

    When ``require_ordering`` is true the resolved instance's *effective*
    ordering permission is checked *before* a client is created or any request
    is made; if it is off, the structured refusal is returned and ``func`` is
    never invoked. ``read_only`` forces ordering off.
    """
    try:
        config = get_settings().resolve(instance)
    except ValueError as exc:
        return _error(exc, error_type="configuration_error")

    if require_ordering and not config.ordering_allowed():
        return dict(ORDERING_DISABLED_PAYLOAD)

    client = AlopeykClient(config)
    try:
        return await func(client)
    except OrderingDisabledError:
        return dict(ORDERING_DISABLED_PAYLOAD)
    except GuardrailError as exc:
        return _error(exc, error_type="validation_error")
    except AlopeykError as exc:
        payload = _error(exc, error_type="api_error")
        if exc.status_code is not None:
            payload["status_code"] = exc.status_code
        if exc.payload is not None:
            payload["details"] = redact_payload(exc.payload)
        return payload
    except Exception as exc:
        return _error(exc, error_type="unexpected_error")
    finally:
        await client.aclose()


def _error(exc: Exception, *, error_type: str) -> dict[str, Any]:
    """Build a redacted error dict from ``exc``."""
    return {"error": redact_token(str(exc)), "error_type": error_type}
