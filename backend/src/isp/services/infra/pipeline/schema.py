# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Pipeline tables. Run by ``database.init_db`` on startup; idempotent.

Named ``search_pipelines`` because some dev databases still hold unrelated
``pipelines`` / ``pipeline_indexes`` tables from an earlier experiment.

Sources reference ``indexes`` with ON DELETE CASCADE, so deleting an index
removes it from every pipeline. Settings stay one JSONB column: they are only
ever read and written with the pipeline, never queried on their own.
"""

PIPELINE_DDL = """
    CREATE TABLE IF NOT EXISTS search_pipelines (
        id          VARCHAR(12)  PRIMARY KEY,
        slug        TEXT         NOT NULL UNIQUE,
        name        VARCHAR(80)  NOT NULL,
        description TEXT         NOT NULL DEFAULT '',
        settings    JSONB        NOT NULL DEFAULT '{}',
        version     VARCHAR(32)  NOT NULL,
        created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
        updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
    CREATE TABLE IF NOT EXISTS search_pipeline_sources (
        pipeline_id  VARCHAR(12)  NOT NULL REFERENCES search_pipelines(id) ON DELETE CASCADE,
        index_id     VARCHAR(12)  NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
        label        VARCHAR(40)  NOT NULL,
        position     INTEGER      NOT NULL DEFAULT 0,
        enabled      BOOLEAN      NOT NULL DEFAULT TRUE,
        fixed_filter JSONB        NOT NULL DEFAULT '{}',
        card_mapping JSONB        NOT NULL DEFAULT '{}',
        PRIMARY KEY (pipeline_id, index_id)
    );
    CREATE INDEX IF NOT EXISTS search_pipeline_sources_index_id ON search_pipeline_sources (index_id);
"""


# Site Builder pages can be built on a pipeline instead of an index. Runs after
# PIPELINE_DDL. Existing pages keep their index; exactly one source is set.
SITE_PAGES_PIPELINE_DDL = """
    ALTER TABLE site_pages ALTER COLUMN index_id DROP NOT NULL;
    ALTER TABLE site_pages
        ADD COLUMN IF NOT EXISTS pipeline_id VARCHAR(12)
        REFERENCES search_pipelines(id) ON DELETE CASCADE;
    CREATE INDEX IF NOT EXISTS site_pages_pipeline_id ON site_pages (pipeline_id);
    DO $$
    BEGIN
        -- A database that already has content pages (no source) uses site_pages_source_by_kind instead.
        IF NOT EXISTS (SELECT 1 FROM pg_constraint
                       WHERE conname IN ('site_pages_one_source', 'site_pages_source_by_kind'))
           AND NOT EXISTS (SELECT 1 FROM site_pages WHERE index_id IS NULL AND pipeline_id IS NULL) THEN
            ALTER TABLE site_pages ADD CONSTRAINT site_pages_one_source
                CHECK ((index_id IS NULL) <> (pipeline_id IS NULL));
        END IF;
    END $$;
"""
