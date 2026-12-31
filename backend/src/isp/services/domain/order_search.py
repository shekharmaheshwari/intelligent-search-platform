# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Order search for the console: text, status bucket, store, date range, sort and
paging, all done in SQL so it stays fast with many orders. ``build_where`` is
pure (filters → SQL + args) so it can be tested without a database.
"""
from __future__ import annotations

from datetime import timedelta

from isp.models.order_search import OrderFilters, OrderPage
from isp.services.domain.order_service import _SELECT, _order
from isp.services.infra.database import get_pool

_CLOSED = "('failed_local', 'expired', 'abandoned')"   # attempts that ended without a payment

# Status chip → condition. Mirrors the console's badges (payment.helpers.ts → badgesOf).
STATUS_SQL = {
    "paid":     "o.payment_status = 'paid'",
    # Stripe finished the checkout but the money hasn't arrived (e.g. a bank debit still settling): don't fulfil yet.
    "authorized": "o.payment_status = 'authorized'",
    "refunded": "o.payment_status IN ('refunded', 'partially_refunded')",
    "failed":   f"(o.payment_status = 'failed' OR (o.payment_status = 'none' AND a.status IN {_CLOSED}))",
    "pending":  f"(o.payment_status = 'none' AND COALESCE(a.status, '') NOT IN {_CLOSED})",
    "review":   "o.needs_review",
    "late":     "o.late_payment",
}

ORDER_BY = {
    "newest":     "o.created_at DESC",
    "oldest":     "o.created_at ASC",
    "total_high": "o.total DESC, o.created_at DESC",
    "total_low":  "o.total ASC, o.created_at DESC",
}


def _like(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def build_where(f: OrderFilters) -> tuple[str, list]:
    """The WHERE clause (with $n placeholders) and its arguments for ``f``."""
    parts: list[str] = []
    args: list = []

    def arg(value) -> str:
        args.append(value)
        return f"${len(args)}"

    if f.q.strip():
        p = arg(_like(f.q.strip()))
        parts.append(f"(o.id ILIKE {p} OR COALESCE(o.provider_payment_id, '') ILIKE {p} OR EXISTS "
                     f"(SELECT 1 FROM order_lines l WHERE l.order_id = o.id AND l.title ILIKE {p}))")
    if f.status != "all":
        parts.append(STATUS_SQL[f.status])
    if f.store_id:
        parts.append(f"o.store_id = {arg(f.store_id)}")
    if f.since:
        parts.append(f"o.created_at >= {arg(f.since)}::date")
    if f.until:
        parts.append(f"o.created_at < {arg(f.until + timedelta(days=1))}::date")
    return (" WHERE " + " AND ".join(parts)) if parts else "", args


async def search_orders(f: OrderFilters) -> OrderPage:
    where, args = build_where(f)
    n = len(args)
    pool = await get_pool()
    async with pool.acquire() as conn:
        total = await conn.fetchval(
            f"SELECT count(*) FROM orders o LEFT JOIN checkout_attempts a ON a.order_id = o.id{where}", *args)
        rows = await conn.fetch(f"{_SELECT}{where} ORDER BY {ORDER_BY[f.sort]} OFFSET ${n + 1} LIMIT ${n + 2}",
                                *args, f.offset, f.limit)
    return OrderPage(items=[_order(dict(r)) for r in rows], total=total, offset=f.offset, limit=f.limit)
