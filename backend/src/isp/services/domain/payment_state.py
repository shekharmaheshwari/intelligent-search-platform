# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
An order's payment state, changed only by verified provider events.

  none -> paid                 (direct: no authorisation step needed)
  none -> authorized -> paid
  none -> failed, authorized -> failed, failed -> paid (the shopper paid another way)
  paid -> partially_refunded -> refunded,  paid -> refunded

Events that would move the state back (an "authorized" after "paid") are
kept as events but don't change it.
"""
from __future__ import annotations

NONE, AUTHORIZED, PAID, FAILED = "none", "authorized", "paid", "failed"
PARTIALLY_REFUNDED, REFUNDED = "partially_refunded", "refunded"

_NEXT: dict[str, frozenset[str]] = {
    NONE:       frozenset({AUTHORIZED, PAID, FAILED}),
    AUTHORIZED: frozenset({PAID, FAILED}),
    FAILED:     frozenset({AUTHORIZED, PAID}),
    PAID:       frozenset({PARTIALLY_REFUNDED, REFUNDED}),
    PARTIALLY_REFUNDED: frozenset({PARTIALLY_REFUNDED, REFUNDED}),
    REFUNDED:   frozenset(),
}

EVENT_KINDS = frozenset({AUTHORIZED, PAID, FAILED, PARTIALLY_REFUNDED, REFUNDED})


def next_status(current: str, event: str) -> str:
    """The state after a verified event; unchanged when the event is late or out of order."""
    return event if event in _NEXT.get(current, frozenset()) else current


def is_paid(status: str) -> bool:
    return status in (PAID, PARTIALLY_REFUNDED, REFUNDED)
