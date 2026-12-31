# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Stores and cart scope. Run by ``database.init_db`` after the cart tables; idempotent.

A store is the merchant a cart and its payment belong to. Every index and
pipeline belongs to one store (existing ones to "default"); a page's store is
its index's or pipeline's, so it can't drift. A cart is bound to one store
when its first item is added (legacy carts are bound or split on claim, see
cart_service.claim_cart).

Cart lines get a ``line_id``: kept while the line exists, new when a product
is removed and added again. Carts get a ``version`` that goes up on every
change, so checkout can tell one cart state from the next.
"""

DEFAULT_STORE = "default"

# Only the cheap, instant steps run as plain DDL; the ones that touch existing
# rows run in store_migration.py (locked, batched, resumable).
STORE_DDL = f"""
    CREATE TABLE IF NOT EXISTS stores (
        id          TEXT         PRIMARY KEY,
        name        VARCHAR(80)  NOT NULL,
        created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
    INSERT INTO stores (id, name) VALUES ('{DEFAULT_STORE}', 'Default store') ON CONFLICT (id) DO NOTHING;

    -- A constant default is stored in the catalogue: no table rewrite.
    ALTER TABLE indexes ADD COLUMN IF NOT EXISTS store_id TEXT NOT NULL DEFAULT '{DEFAULT_STORE}';
    ALTER TABLE search_pipelines ADD COLUMN IF NOT EXISTS store_id TEXT NOT NULL DEFAULT '{DEFAULT_STORE}';
    ALTER TABLE carts ADD COLUMN IF NOT EXISTS store_id TEXT;
    ALTER TABLE carts ADD COLUMN IF NOT EXISTS version  BIGINT NOT NULL DEFAULT 0;
"""
