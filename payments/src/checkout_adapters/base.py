# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
What a payment provider adapter does. One module per provider; applications
only use this interface, so adding a provider changes nothing else.

The interface is provisional until a second provider has used it (0.x releases).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Protocol

from checkout_adapters.config import ProviderConfig
from checkout_adapters.totals import ProviderTotals


@dataclass(frozen=True)
class SnapshotLine:
    title: str
    quantity: int
    unit_price: int
    tax_code: str = ""


@dataclass(frozen=True)
class Snapshot:
    """The frozen order a payment page is made from. Same snapshot + same key = same request."""
    order_id: str
    attempt_id: str
    currency: str
    lines: list[SnapshotLine]
    success_url: str
    cancel_url: str
    cart_id: str = ""          # sent to the provider and echoed back, so the application can match the cart
    expires_at: int = 0        # unix time the payment page closes; fixed per attempt so retries match


@dataclass(frozen=True)
class Connection:
    """One provider account, as the application loaded it. The library never stores keys."""
    id: str
    mode: str                  # "test" or "live"
    config: ProviderConfig
    secret_key: str
    webhook_secret: str


@dataclass(frozen=True)
class SessionOpen:
    session_id: str
    url: str
    expires_at: datetime | None = None


# How a payment page ended when the application closed it: it can't be paid any more ("expired"),
# or it was already completed by the shopper ("complete").
Closed = Literal["expired", "complete"]


class DefiniteFailure(Exception):
    """The provider refused the request: no session exists, a new attempt may start."""


class OutcomeUnknown(Exception):
    """No clear answer (timeout, network, 5xx): a session may exist; reconcile with the same key."""


class InvalidEvent(Exception):
    """A webhook that isn't genuine, or isn't for this connection's mode."""


# The common result of a verified webhook. Each adapter maps its provider's statuses onto these.
EventKind = Literal["paid", "authorized", "failed", "expired", "refunded", "partially_refunded", "ignored"]


@dataclass(frozen=True)
class ProviderEvent:
    event_id: str
    kind: EventKind
    session_id: str = ""
    payment_ref: str = ""
    totals: ProviderTotals | None = None
    raw_type: str = ""
    extra: dict = field(default_factory=dict)


class PaymentAdapter(Protocol):
    name: str

    async def create_checkout(self, snapshot: Snapshot, conn: Connection, idempotency_key: str) -> SessionOpen:
        """Make (or, for a key already used, return) the hosted payment page."""
        ...

    async def close_checkout(self, session_id: str, conn: Connection) -> Closed:
        """Make sure the payment page can't be paid any more, and say how it ended.
        Raises OutcomeUnknown when that can't be confirmed (it may still be payable)."""
        ...

    def parse_webhook(self, raw_body: bytes, headers: dict[str, str], conn: Connection) -> ProviderEvent:
        """Verify and read a webhook; raises InvalidEvent when it isn't genuine."""
        ...

    def check_keys(self, conn: Connection, *, for_checkout: bool = True) -> list[str]:
        """Problems with the saved keys for this mode ('' list = fine)."""
        ...
