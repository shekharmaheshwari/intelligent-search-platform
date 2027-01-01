# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Compatibility path: the Stripe adapter lives in checkout_adapters.stripe."""
from __future__ import annotations

from checkout_adapters.stripe import API, SESSION_MINUTES, TOLERANCE_S, StripeAdapter, session_form, verify_signature

__all__ = ["API", "SESSION_MINUTES", "TOLERANCE_S", "StripeAdapter", "session_form", "verify_signature"]
