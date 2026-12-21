# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Sites table, and the page columns that tie a page to a site and give its kind."""

SITES_DDL = """
    CREATE TABLE IF NOT EXISTS sites (
        id          TEXT         PRIMARY KEY DEFAULT gen_random_uuid()::text,
        slug        TEXT         NOT NULL UNIQUE,
        name        TEXT         NOT NULL,
        config      JSONB        NOT NULL,
        created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
        updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
    ALTER TABLE site_pages ADD COLUMN IF NOT EXISTS site_id TEXT REFERENCES sites(id) ON DELETE SET NULL;
    ALTER TABLE site_pages ADD COLUMN IF NOT EXISTS kind TEXT NOT NULL DEFAULT 'search';
    CREATE INDEX IF NOT EXISTS site_pages_site_id ON site_pages (site_id);
    -- Content pages have no source; search pages exactly one (replaces site_pages_one_source).
    ALTER TABLE site_pages DROP CONSTRAINT IF EXISTS site_pages_one_source;
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'site_pages_source_by_kind') THEN
            ALTER TABLE site_pages ADD CONSTRAINT site_pages_source_by_kind CHECK (
                (kind = 'content' AND index_id IS NULL AND pipeline_id IS NULL)
                OR (kind = 'search' AND (index_id IS NULL) <> (pipeline_id IS NULL)));
        END IF;
    END $$;
"""
