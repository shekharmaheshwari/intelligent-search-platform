# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Background tidy-up of checkout attempts (runs every minute):

* unknown (or stuck "creating") attempts are asked again with the same
  provider idempotency key, so a session the provider did make is found and
  no second one is created; after MAX_TRIES the order is marked for review;
* open attempts past their expiry are marked abandoned (a payment that still
  arrives is recorded, flagged late).

Off with CHECKOUT_RECONCILE_ENABLED=false.
"""
from __future__ import annotations

import asyncio
import logging
import os

from isp.services.domain import attempt_state as A
from isp.services.domain import checkout_service
from isp.services.infra.database import get_pool

log = logging.getLogger(__name__)
INTERVAL_S = 60
MAX_TRIES = 8
_task: asyncio.Task | None = None


async def run_once() -> int:
    """One pass; returns how many attempts it looked at."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT id, reconcile_tries, order_id FROM checkout_attempts
                WHERE status = 'unknown' OR (status = 'creating' AND created_at < now() - interval '30 seconds')
                ORDER BY updated_at LIMIT 50""")
        await conn.execute(
            "UPDATE checkout_attempts SET status = $1, updated_at = now() WHERE status = 'open' AND expires_at < now()",
            A.ABANDONED)
    for r in rows:
        if r["reconcile_tries"] >= MAX_TRIES:
            async with pool.acquire() as conn:
                await conn.execute(
                    "UPDATE orders SET needs_review = TRUE, review_reason = $2 WHERE id = $1 AND NOT needs_review",
                    r["order_id"], "The payment page's outcome is still unknown; check the provider's dashboard")
            continue
        try:
            await checkout_service.create_session(r["id"])
        except Exception:  # noqa: BLE001 — one bad attempt must not stop the others
            log.exception("Reconciling checkout attempt %s failed", r["id"])
    return len(rows)


async def _loop() -> None:
    while True:
        try:
            await run_once()
        except Exception:  # noqa: BLE001
            log.exception("Checkout reconcile pass failed")
        await asyncio.sleep(INTERVAL_S)


def start() -> None:
    global _task
    if os.getenv("CHECKOUT_RECONCILE_ENABLED", "true").lower() == "false":
        return
    if _task is None or _task.done():
        _task = asyncio.create_task(_loop())


async def stop() -> None:
    global _task
    task, _task = _task, None
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
