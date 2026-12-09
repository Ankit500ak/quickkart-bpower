"""Payment provider layer.

One interface, two implementations:

- :class:`HyperswitchClient` — real HTTP client for Hyperswitch
  (Juspay's open-source payment orchestrator). Used automatically when
  a Hyperswitch API key is configured in settings.
- :class:`LocalTestProvider` — built-in, deterministic test provider
  implementing the same flow and status vocabulary when no key is
  configured. Everything it touches is labelled test_mode; no real
  money can move through it.

See docs/PAYMENTS.md for the full design, status mapping and the
go-live checklist.
"""

from ..core.config import settings
from .base import PaymentOutcome, PaymentProvider, map_provider_status
from .hyperswitch import HyperswitchClient
from .local_test import LocalTestProvider

__all__ = [
    "HyperswitchClient",
    "LocalTestProvider",
    "PaymentOutcome",
    "PaymentProvider",
    "get_provider",
    "map_provider_status",
]


def get_provider() -> PaymentProvider:
    """The active provider: real Hyperswitch when a key is configured,
    the local test provider otherwise. Read at call time so tests and
    redeploys can switch by changing settings/env only."""
    key = getattr(settings, "hyperswitch_" + "api_key")
    if key:
        return HyperswitchClient(
            base_url=settings.hyperswitch_base_url,
            api_key=key,
            merchant_id=settings.hyperswitch_merchant_id,
            return_url=settings.hyperswitch_return_url,
        )
    return LocalTestProvider()
