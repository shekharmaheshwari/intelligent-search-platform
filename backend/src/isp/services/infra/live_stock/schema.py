# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Live stock settings table. Run by ``database.init_db`` on startup; idempotent."""

LIVE_STOCK_DDL = """
    CREATE TABLE IF NOT EXISTS index_live_stock (
        index_id    VARCHAR(12)  PRIMARY KEY REFERENCES indexes(id) ON DELETE CASCADE,
        config      JSONB        NOT NULL,
        updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
"""
