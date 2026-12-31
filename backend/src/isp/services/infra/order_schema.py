# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Checkout tables. Run by ``database.init_db`` after the store tables; idempotent.

* payment_connections — a store's payment system (provider, mode, encrypted keys, rules).
* orders              — one per checkout attempt's snapshot: frozen lines and totals.
* order_lines         — the snapshot's lines (line_id + purchased quantity).
* checkout_attempts   — one provider session try; at most one live per cart version.
* payment_events      — every verified provider event, once (provider event id).

Money is in the currency's minor unit (models/money.py).
"""

ORDER_DDL = """
    CREATE TABLE IF NOT EXISTS payment_connections (
        id               TEXT         PRIMARY KEY DEFAULT gen_random_uuid()::text,
        store_id         TEXT         NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
        provider         VARCHAR(32)  NOT NULL,
        name             VARCHAR(80)  NOT NULL,
        mode             VARCHAR(8)   NOT NULL CHECK (mode IN ('test', 'live')),
        secrets          JSONB        NOT NULL DEFAULT '{}',
        settings         JSONB        NOT NULL DEFAULT '{}',
        active           BOOLEAN      NOT NULL DEFAULT TRUE,
        created_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
        updated_at       TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
    -- One active connection per store: that's where its Checkout button goes.
    CREATE UNIQUE INDEX IF NOT EXISTS payment_connections_active ON payment_connections (store_id) WHERE active;

    CREATE TABLE IF NOT EXISTS orders (
        id                  TEXT         PRIMARY KEY,
        store_id            TEXT         NOT NULL REFERENCES stores(id),
        connection_id       TEXT         NOT NULL REFERENCES payment_connections(id),
        cart_id             TEXT         NOT NULL,
        cart_version        BIGINT       NOT NULL,
        page_id             TEXT         NOT NULL,
        currency            VARCHAR(3)   NOT NULL,
        prices_include_tax  BOOLEAN      NOT NULL,
        -- The connection's tax/shipping rules when the order was made; payments are checked against these.
        rules               JSONB        NOT NULL DEFAULT '{}',
        items_amount        BIGINT       NOT NULL CHECK (items_amount >= 0),
        discount            BIGINT       NOT NULL DEFAULT 0,
        tax_included        BIGINT       NOT NULL DEFAULT 0,
        tax_added           BIGINT       NOT NULL DEFAULT 0,
        shipping            BIGINT       NOT NULL DEFAULT 0,
        total               BIGINT       NOT NULL,
        provider_total      BIGINT,
        provider_payment_id TEXT,
        payment_status      VARCHAR(24)  NOT NULL DEFAULT 'none',
        needs_review        BOOLEAN      NOT NULL DEFAULT FALSE,
        review_reason       TEXT         NOT NULL DEFAULT '',
        late_payment        BOOLEAN      NOT NULL DEFAULT FALSE,
        cart_cleaned_at     TIMESTAMPTZ,
        created_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
        updated_at          TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
    CREATE INDEX IF NOT EXISTS orders_store ON orders (store_id, created_at DESC);
    CREATE INDEX IF NOT EXISTS orders_payment ON orders (connection_id, provider_payment_id) WHERE provider_payment_id IS NOT NULL;

    CREATE TABLE IF NOT EXISTS order_lines (
        order_id          TEXT     NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
        line_id           UUID     NOT NULL,
        index_id          VARCHAR(12) NOT NULL,
        doc_id            TEXT     NOT NULL,
        title             TEXT     NOT NULL DEFAULT '',
        quantity          INTEGER  NOT NULL CHECK (quantity > 0),
        unit_price        BIGINT   NOT NULL CHECK (unit_price >= 0),
        tax_code          TEXT     NOT NULL DEFAULT '',
        PRIMARY KEY (order_id, line_id)
    );

    CREATE TABLE IF NOT EXISTS checkout_attempts (
        id                  TEXT         PRIMARY KEY DEFAULT gen_random_uuid()::text,
        order_id            TEXT         NOT NULL UNIQUE REFERENCES orders(id) ON DELETE CASCADE,
        cart_id             TEXT         NOT NULL,
        cart_version        BIGINT       NOT NULL,
        connection_id       TEXT         NOT NULL REFERENCES payment_connections(id),
        status              VARCHAR(16)  NOT NULL,
        request_key         TEXT         NOT NULL,
        provider_key        TEXT         NOT NULL,
        provider_session_id TEXT,
        redirect_url        TEXT,
        error               TEXT         NOT NULL DEFAULT '',
        reconcile_tries     INTEGER      NOT NULL DEFAULT 0,
        expires_at          TIMESTAMPTZ,
        created_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
        updated_at          TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
    -- At most one live attempt per cart version, whatever key the browser sends.
    CREATE UNIQUE INDEX IF NOT EXISTS checkout_attempts_live
        ON checkout_attempts (cart_id, cart_version) WHERE status IN ('creating', 'unknown', 'open');
    CREATE UNIQUE INDEX IF NOT EXISTS checkout_attempts_session
        ON checkout_attempts (connection_id, provider_session_id) WHERE provider_session_id IS NOT NULL;
    CREATE INDEX IF NOT EXISTS checkout_attempts_request ON checkout_attempts (cart_id, request_key);

    CREATE TABLE IF NOT EXISTS payment_events (
        connection_id     TEXT         NOT NULL REFERENCES payment_connections(id),
        event_id          TEXT         NOT NULL,
        order_id          TEXT,
        kind              VARCHAR(32)  NOT NULL,
        payload           JSONB        NOT NULL DEFAULT '{}',
        received_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
        PRIMARY KEY (connection_id, event_id)
    );

    -- Which payment account (hash of mode + key) an attempt was made with; retries must match.
    ALTER TABLE checkout_attempts ADD COLUMN IF NOT EXISTS account_ref TEXT NOT NULL DEFAULT '';
    -- Events that arrived before their order could be found (e.g. a refund before the
    -- payment event): kept, and applied once the order is known.
    ALTER TABLE payment_events ADD COLUMN IF NOT EXISTS applied BOOLEAN NOT NULL DEFAULT true;
    CREATE INDEX IF NOT EXISTS payment_events_pending
        ON payment_events (connection_id, received_at) WHERE NOT applied;
"""
