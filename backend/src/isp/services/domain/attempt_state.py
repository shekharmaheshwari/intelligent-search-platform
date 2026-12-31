# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
A checkout attempt's own state: ISP's try at making a provider payment page.
Separate from the payment's state (payment_state.py), which only a verified
provider event changes.

  creating -> open          the provider returned a session and its URL
  creating -> failed_local  the provider definitely refused (bad request)
  creating -> unknown       timeout / network error / 5xx: the session may exist
  unknown  -> open          reconciling (same idempotency key) found it
  unknown  -> failed_local  reconciling proved there is none
  unknown  -> expired / completed  a verified event for the session arrived first
  open     -> completed     a verified payment arrived
  open     -> expired       the provider says the session expired
  open     -> abandoned     ISP's own timeout passed
"""
from __future__ import annotations

CREATING, UNKNOWN, OPEN, FAILED_LOCAL = "creating", "unknown", "open", "failed_local"
COMPLETED, EXPIRED, ABANDONED = "completed", "expired", "abandoned"

# Attempts that still hold their cart version: no second attempt may start for it.
LIVE = frozenset({CREATING, UNKNOWN, OPEN})

_NEXT: dict[str, frozenset[str]] = {
    CREATING: frozenset({OPEN, FAILED_LOCAL, UNKNOWN}),
    UNKNOWN:  frozenset({OPEN, FAILED_LOCAL, UNKNOWN, EXPIRED, COMPLETED}),
    OPEN:     frozenset({COMPLETED, EXPIRED, ABANDONED}),
    # A verified payment completes an attempt even after ISP gave up on it.
    EXPIRED:  frozenset({COMPLETED}),
    ABANDONED: frozenset({COMPLETED, EXPIRED}),
    FAILED_LOCAL: frozenset({COMPLETED}),
    COMPLETED: frozenset(),
}


def can_move(current: str, to: str) -> bool:
    return to in _NEXT.get(current, frozenset())


def reply_status(status: str) -> str:
    """What the browser is told: open (go), pending (ask again) or failed (start again)."""
    if status == OPEN:
        return "open"
    if status in (CREATING, UNKNOWN):
        return "pending"
    return "failed"
