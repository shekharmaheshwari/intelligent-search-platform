# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Shopping cart tables. Run by ``database.init_db`` on startup; idempotent.

A cart id is a random UUID that the shopper's browser keeps; it is the only
key to the cart, like a session token. Lines keep a price snapshot taken from
the index when the line was last changed, so totals never come from the browser.
"""

CART_DDL = """
    CREATE TABLE IF NOT EXISTS carts (
        id          TEXT         PRIMARY KEY DEFAULT gen_random_uuid()::text,
        currency    VARCHAR(3)   NOT NULL DEFAULT '',
        created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
        updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
    CREATE TABLE IF NOT EXISTS cart_items (
        cart_id          TEXT         NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
        page_id          TEXT         NOT NULL,
        index_id         VARCHAR(12)  NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
        doc_id           TEXT         NOT NULL,
        quantity         INTEGER      NOT NULL CHECK (quantity > 0),
        unit_price_cents BIGINT       NOT NULL CHECK (unit_price_cents >= 0),
        title            TEXT         NOT NULL DEFAULT '',
        image            TEXT         NOT NULL DEFAULT '',
        url              TEXT         NOT NULL DEFAULT '',
        added_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
        PRIMARY KEY (cart_id, index_id, doc_id)
    );
"""
