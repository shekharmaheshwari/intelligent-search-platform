# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Compatibility path: the adapter interface lives in checkout_adapters.base."""
from __future__ import annotations

from checkout_adapters.base import (
    Closed, Connection, DefiniteFailure, EventKind, InvalidEvent, OutcomeUnknown, PaymentAdapter, ProviderEvent,
    SessionOpen, Snapshot, SnapshotLine,
)
from checkout_adapters.config import ProviderConfig
from checkout_adapters.totals import ProviderTotals

__all__ = ["Closed", "Connection", "DefiniteFailure", "EventKind", "InvalidEvent", "OutcomeUnknown", "PaymentAdapter",
           "ProviderConfig", "ProviderEvent", "ProviderTotals", "SessionOpen", "Snapshot", "SnapshotLine"]
