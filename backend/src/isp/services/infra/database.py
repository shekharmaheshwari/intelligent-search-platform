# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
PostgreSQL connection pool and schema initialisation.

``get_pool()`` is a lazy singleton — the pool is created once on first access
and reused for the lifetime of the process.  ``init_db()`` is called from the
FastAPI lifespan handler on every startup; all ``CREATE TABLE`` statements use
``IF NOT EXISTS`` so they are safe to re-run against an existing database.
"""
from __future__ import annotations
import asyncpg
from isp.config import settings
from isp.services.infra.pipeline.schema import PIPELINE_DDL, SITE_PAGES_PIPELINE_DDL
from isp.services.infra.cart_schema import CART_DDL
from isp.services.infra.store_schema import STORE_DDL
from isp.services.infra import store_migration
from isp.services.infra.order_schema import ORDER_DDL
from isp.services.infra.live_stock.schema import LIVE_STOCK_DDL

_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    """Return (and lazily create) the shared asyncpg connection pool."""
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(settings.database_url, min_size=2, max_size=10)
    return _pool


async def init_db() -> None:
    """
    Create all required tables if they do not exist.

    Called once from the FastAPI lifespan handler before the app starts serving
    requests.  Adding new tables here is the only migration step required for
    this schema; no external migration tool is used. The whole schema runs under
    one advisory lock, so backend instances starting together take turns.
    """
    pool = await get_pool()
    async with pool.acquire() as conn, store_migration.locked(conn):
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS indexes (
                id              VARCHAR(12)  PRIMARY KEY,
                name            VARCHAR(80)  NOT NULL,
                description     TEXT         DEFAULT '',
                created_at      VARCHAR(30)  NOT NULL,
                doc_count       INTEGER      DEFAULT 0,
                last_ingested   VARCHAR(30),
                status          VARCHAR(20)  DEFAULT 'ready',
                connectors      JSONB        DEFAULT '[]',
                collection_name VARCHAR(200) DEFAULT '',
                is_external     BOOLEAN      DEFAULT FALSE,
                external_collection  VARCHAR(200) DEFAULT '',
                external_filter      VARCHAR(500) DEFAULT '',
                external_query_by    VARCHAR(100) DEFAULT 'display',
                external_title_field VARCHAR(100) DEFAULT 'display',
                external_url_field   TEXT         DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS ingest_status (
                index_id VARCHAR(12) PRIMARY KEY,
                state    VARCHAR(20) DEFAULT 'idle',
                total    INTEGER     DEFAULT 0,
                indexed  INTEGER     DEFAULT 0,
                error    TEXT        DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS deleted_splits (
                split_key TEXT PRIMARY KEY
            );

            CREATE TABLE IF NOT EXISTS extensions (
                id          VARCHAR(12)  PRIMARY KEY,
                name        VARCHAR(120) NOT NULL,
                description TEXT         DEFAULT '',
                code        TEXT         NOT NULL DEFAULT '',
                type        VARCHAR(20)  NOT NULL DEFAULT 'transform',
                created_at  VARCHAR(30)  NOT NULL,
                updated_at  VARCHAR(30)  NOT NULL
            );

            CREATE TABLE IF NOT EXISTS index_extensions (
                index_id     VARCHAR(12) NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
                extension_id VARCHAR(12) NOT NULL REFERENCES extensions(id) ON DELETE CASCADE,
                run_order    INTEGER     NOT NULL DEFAULT 0,
                enabled      BOOLEAN     NOT NULL DEFAULT TRUE,
                PRIMARY KEY (index_id, extension_id)
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS search_events (
                id          BIGSERIAL    PRIMARY KEY,
                index_id    VARCHAR(12)  REFERENCES indexes(id) ON DELETE CASCADE,
                session_id  VARCHAR(64),
                query       TEXT,
                doc_id      VARCHAR(128),
                rank        INTEGER,
                clicked     BOOLEAN      DEFAULT FALSE,
                source      VARCHAR(32),
                created_at  BIGINT
            );

            CREATE TABLE IF NOT EXISTS training_runs (
                id             BIGSERIAL    PRIMARY KEY,
                index_id       VARCHAR(12)  REFERENCES indexes(id) ON DELETE CASCADE,
                case_name      VARCHAR(8),
                model_type     VARCHAR(64),
                n_events       INTEGER,
                n_docs_scored  INTEGER,
                metric_name    TEXT,
                metric_value   DOUBLE PRECISION,
                trained_at     BIGINT
            );

            -- Learned query boost (Case B) — see services/domain/query_boost/store.py.
            CREATE TABLE IF NOT EXISTS query_boost_clusters (
                index_id     VARCHAR(12)  NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
                cluster_id   INTEGER      NOT NULL,
                queries      TEXT[]       NOT NULL,
                centroid     DOUBLE PRECISION[],
                embed_model  VARCHAR(50)  DEFAULT '',
                trained_at   BIGINT,
                PRIMARY KEY (index_id, cluster_id)
            );

            CREATE TABLE IF NOT EXISTS query_boosts (
                index_id       VARCHAR(12)   NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
                cluster_id     INTEGER       NOT NULL,
                doc_id         VARCHAR(128)  NOT NULL,
                boost          DOUBLE PRECISION NOT NULL,
                n_impressions  INTEGER,
                n_clicks       INTEGER,
                PRIMARY KEY (index_id, cluster_id, doc_id)
            );

            -- Bumped by every query-boost model save/delete; a training run
            -- publishes only if it is unchanged since the run started.
            CREATE TABLE IF NOT EXISTS query_boost_generations (
                index_id    VARCHAR(12)  PRIMARY KEY REFERENCES indexes(id) ON DELETE CASCADE,
                generation  BIGINT       NOT NULL DEFAULT 0
            );

            -- Per-index batch-learning schedule for the query boost
            -- (services/domain/query_boost/schedule*.py). Times are epoch seconds.
            CREATE TABLE IF NOT EXISTS query_boost_schedules (
                index_id          VARCHAR(12)  PRIMARY KEY REFERENCES indexes(id) ON DELETE CASCADE,
                enabled           BOOLEAN      NOT NULL DEFAULT FALSE,
                days              INTEGER      NOT NULL DEFAULT 30,
                run_hour_utc      SMALLINT     NOT NULL DEFAULT 2,
                enabled_at        BIGINT,
                updated_at        BIGINT,
                last_run_at       BIGINT,
                last_finished_at  BIGINT,
                last_status       VARCHAR(20)  DEFAULT '',
                last_message      TEXT         DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS reindex_schedules (
                index_id          VARCHAR(12)  PRIMARY KEY REFERENCES indexes(id) ON DELETE CASCADE,
                enabled           BOOLEAN      NOT NULL DEFAULT FALSE,
                frequency         VARCHAR(10)  NOT NULL DEFAULT 'daily',
                every_hours       SMALLINT     NOT NULL DEFAULT 6,
                run_hour_utc      SMALLINT     NOT NULL DEFAULT 2,
                weekday           SMALLINT     NOT NULL DEFAULT 0,
                mode              VARCHAR(10)  NOT NULL DEFAULT 'rebuild',
                enabled_at        BIGINT,
                updated_at        BIGINT,
                last_run_at       BIGINT,
                last_finished_at  BIGINT,
                last_status       VARCHAR(20)  DEFAULT '',
                last_message      TEXT         DEFAULT '',
                failures          SMALLINT     NOT NULL DEFAULT 0,
                version           INTEGER      NOT NULL DEFAULT 0
            );
            -- Bumped on every save; claim() rejects a run decided on an older copy.
            ALTER TABLE reindex_schedules ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 0;

            CREATE TABLE IF NOT EXISTS api_keys (
                id          VARCHAR(12)  PRIMARY KEY,
                index_id    VARCHAR(12)  NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
                label       TEXT         NOT NULL,
                key_hash    TEXT         NOT NULL UNIQUE,
                created_at  TEXT         NOT NULL
            );

            -- Manually entered documents. Postgres is the source of truth: a
            -- rebuild drops and recreates the Typesense collection, then
            -- re-embeds and re-upserts every row here for that index.
            CREATE TABLE IF NOT EXISTS manual_documents (
                index_id    VARCHAR(12)  NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
                doc_id      VARCHAR(64)  NOT NULL,
                payload     JSONB        NOT NULL,
                created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
                updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
                PRIMARY KEY (index_id, doc_id)
            );
        """)
        # Idempotent column additions for extensions — safe to run on existing databases.
        await conn.execute("""
            ALTER TABLE extensions
            ADD COLUMN IF NOT EXISTS type VARCHAR(20) NOT NULL DEFAULT 'transform';
        """)
        # Idempotent column additions — safe to run on existing databases.
        await conn.execute("""
            ALTER TABLE ingest_status
            ADD COLUMN IF NOT EXISTS crawled INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS retries INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS failed  INTEGER DEFAULT 0;
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS embed_model VARCHAR(50) DEFAULT '';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS version_boost BOOLEAN DEFAULT FALSE;
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS intent_label TEXT DEFAULT '';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS slug VARCHAR(120) DEFAULT '';
        """)
        # Partial unique index on slug — only non-empty slugs are constrained so
        # the column can hold '' during the window between init_db and seed_slugs.
        # Using a CREATE INDEX (not ALTER TABLE ... UNIQUE) because PostgreSQL
        # partial uniqueness requires an index, not a table constraint.
        await conn.execute("""
            DO $$ BEGIN
              IF NOT EXISTS (
                SELECT 1 FROM pg_indexes
                WHERE indexname = 'indexes_slug_unique'
              ) THEN
                CREATE UNIQUE INDEX indexes_slug_unique
                ON indexes (slug)
                WHERE slug <> '';
              END IF;
            END $$;
        """)
        # Indexes on search_events — idempotent via IF NOT EXISTS.
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS search_events_index_doc_created
            ON search_events (index_id, doc_id, created_at);
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS search_events_created
            ON search_events (created_at);
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS affinity_dimensions JSONB DEFAULT '[]';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS viewed_item_policy JSONB
                DEFAULT '{"mode": "penalise", "value": 0.05}';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS boost_rules JSONB DEFAULT '[]';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS field_config JSONB DEFAULT '[]';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS chat_persona_config JSONB DEFAULT '{}';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS superlative_field_map JSONB DEFAULT '{}';
        """)
        # Image search: per-index config, plus a cache of product-image vectors keyed
        # by (model, image URL) so rebuilds only embed new or changed images.
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS image_search JSONB DEFAULT '{}';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS chunking JSONB DEFAULT '{}';
        """)
        await conn.execute("""
            ALTER TABLE indexes
            ADD COLUMN IF NOT EXISTS pdp_config JSONB DEFAULT '{}';
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS image_embeddings (
                model       VARCHAR(80)  NOT NULL,
                url_hash    CHAR(64)     NOT NULL,
                url         TEXT         NOT NULL,
                vec         REAL[]       NOT NULL,
                created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
                PRIMARY KEY (model, url_hash)
            );
        """)
        # Site Builder pages (routers/pages.py). The whole page is one PageConfig JSON;
        # ids are UUIDs so links to pages imported from the standalone builder keep working.
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS site_pages (
                id          TEXT         PRIMARY KEY DEFAULT gen_random_uuid()::text,
                index_id    VARCHAR(12)  NOT NULL REFERENCES indexes(id) ON DELETE CASCADE,
                slug        TEXT         UNIQUE,
                config      JSONB        NOT NULL,
                created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
                updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS site_pages_index_id ON site_pages (index_id);
        """)
        # Pipelines (routers/pipelines.py): one search API over several indexes.
        await conn.execute(PIPELINE_DDL)
        await conn.execute(SITE_PAGES_PIPELINE_DDL)
        # Shopping carts (routers/cart.py) for published pages.
        await conn.execute(CART_DDL)
        # Stores (cart scope) and checkout (orders, attempts, payment events).
        await conn.execute(STORE_DDL)
        await store_migration.migrate(conn)     # batched, resumable steps on existing rows
        await conn.execute(ORDER_DDL)
        await conn.execute(LIVE_STOCK_DDL)
        # Seed intent labels for the four known ISP indexes (idempotent).
        for col_name, label in [
            ("isp_22ffabfef4d1", "device"),
            ("isp_847bf1f24c72", "accessory"),
            ("isp_8bf92948e950", "smartwatch"),
            ("isp_9ed56100f220", "tablet"),
        ]:
            await conn.execute(
                "UPDATE indexes SET intent_label = $1 WHERE collection_name = $2 AND intent_label = ''",
                label, col_name,
            )
