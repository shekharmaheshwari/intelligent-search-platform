# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Taking what was paid for out of the cart, exactly once.

Each order line names the cart line it came from (``line_id``) and how many
were bought. On the first verified payment, in the same transaction as the
order's paid transition, each such cart line loses that many (never below
zero; at zero it goes). A line removed and added again has a new ``line_id``
and is left alone, as is anything added while the payment was pending.
"""
from __future__ import annotations


async def remove_purchased(conn, order_id: str, cart_id: str) -> bool:
    """Run inside the order's transaction, with the order row locked. False when already done."""
    done = await conn.fetchval("SELECT cart_cleaned_at IS NOT NULL FROM orders WHERE id = $1", order_id)
    if done:
        return False
    await conn.execute("SELECT 1 FROM carts WHERE id = $1 FOR UPDATE", cart_id)
    lines = await conn.fetch("SELECT line_id, quantity FROM order_lines WHERE order_id = $1", order_id)
    for line in lines:
        await conn.execute("DELETE FROM cart_items WHERE cart_id = $1 AND line_id = $2 AND quantity <= $3",
                           cart_id, line["line_id"], line["quantity"])
        await conn.execute("UPDATE cart_items SET quantity = quantity - $3 WHERE cart_id = $1 AND line_id = $2",
                           cart_id, line["line_id"], line["quantity"])
    await conn.execute(
        "UPDATE carts SET version = version + 1, updated_at = now(), currency = CASE WHEN EXISTS "
        "(SELECT 1 FROM cart_items WHERE cart_id = $1) THEN currency ELSE '' END WHERE id = $1", cart_id)
    await conn.execute("UPDATE orders SET cart_cleaned_at = now() WHERE id = $1", order_id)
    return True
