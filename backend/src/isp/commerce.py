# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
The one switch for commerce (checkout, payments, stores, orders): COMMERCE_ENABLED,
on by default. Off (COMMERCE_ENABLED=false), none of these APIs are served (404), the reconcile job
doesn't run, and /v1/features reports it so every UI hides them. Carts, search,
PDP and pages work either way.
"""
from __future__ import annotations

from fastapi import FastAPI

from isp.config import settings
from isp.routers import checkout, orders, payment_connections, stores

ROUTERS = (checkout, payment_connections, orders, stores)
# Admin API paths of those routers. Off, the auth middleware answers 404 for them before
# asking for a login, so a disabled feature looks the same with or without auth.
ADMIN_PREFIXES = ("/v1/payment-connections", "/v1/orders", "/v1/stores")


def enabled() -> bool:
    return settings.commerce_enabled


def is_off_path(path: str) -> bool:
    """True for a commerce admin path while commerce is off."""
    return not enabled() and any(path == p or path.startswith(p + "/") for p in ADMIN_PREFIXES)


def include_routers(app: FastAPI, on: bool | None = None) -> None:
    if on if on is not None else enabled():
        for module in ROUTERS:
            app.include_router(module.router, prefix="/v1")


def start_jobs(on: bool | None = None) -> bool:
    """Start the background reconcile of unknown checkout outcomes; returns whether it was started."""
    if not (on if on is not None else enabled()):
        return False
    from isp.services.domain import attempt_reconcile
    attempt_reconcile.start()            # also off via CHECKOUT_RECONCILE_ENABLED=false
    return True


async def stop_jobs() -> None:
    from isp.services.domain import attempt_reconcile
    await attempt_reconcile.stop()
