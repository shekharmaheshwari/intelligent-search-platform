# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
PgPipelineRepository against a real Postgres (DATABASE_URL, or the local dev
database). Each test runs in one transaction that is rolled back, so it leaves
no rows or tables behind. Skipped when no database is reachable.
"""
import asyncio
import os
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import replace

import asyncpg
import pytest

from isp.services.domain.pipeline.errors import InvalidPipeline, SlugTaken
from isp.services.domain.pipeline.models import (
    Pipeline,
    PipelineSettings,
    PipelineSource,
)
from isp.services.infra.pipeline.pg_repository import (
    PgPipelineRepository,
    settings_from_json,
)
from isp.services.infra.pipeline.schema import PIPELINE_DDL

_DSN = os.environ.get("DATABASE_URL", "postgresql://isp:isp-dev-password@localhost:5432/isp")


class _OneConnPool:
    """Pool stand-in that hands out one connection (inside the test's transaction)."""
    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


def _in_rolled_back_tx(test):
    async def run():
        try:
            conn = await asyncpg.connect(_DSN, timeout=2)
        except (TimeoutError, OSError, asyncpg.PostgresError) as exc:
            pytest.skip(f"no Postgres: {exc}")
        tx = conn.transaction()
        await tx.start()
        try:
            await conn.execute(PIPELINE_DDL)
            ids = [uuid.uuid4().hex[:12] for _ in range(2)]
            for i in ids:
                await conn.execute(
                    "INSERT INTO indexes (id, name, description, created_at) VALUES ($1, $2, '', $3)",
                    i, f"pytest {i}", str(int(time.time())))

            async def get_pool():
                return _OneConnPool(conn)
            await test(PgPipelineRepository(get_pool), conn, ids)
        finally:
            await tx.rollback()
            await conn.close()
    asyncio.run(run())


def _pipeline(ids, **kw) -> Pipeline:
    defaults = {
        "id": uuid.uuid4().hex[:12], "slug": f"pytest-{uuid.uuid4().hex[:8]}", "name": "Store",
        "description": "d", "settings": PipelineSettings(merge_strategy="interleave", max_all_page=5),
        "sources": (PipelineSource(ids[1], "Accessories", 1, fixed_filter={"in_stock": ["true"]}),
                 PipelineSource(ids[0], "Phones", 0, enabled=False, card_mapping={"title": "name"})),
    }
    return Pipeline(**{**defaults, **kw})


def test_save_then_get_by_id_and_slug_round_trips():
    async def t(repo, _conn, ids):
        p = _pipeline(ids)
        saved = await repo.save(p)
        assert saved.version and saved.version != p.version
        for ref in (p.id, p.slug):
            got = await repo.get(ref)
            assert got == replace(saved, sources=tuple(sorted(p.sources, key=lambda s: s.position)))
        assert await repo.get("no-such-pipeline") is None
    _in_rolled_back_tx(t)


def test_update_replaces_sources_and_bumps_version():
    async def t(repo, _conn, ids):
        first = await repo.save(_pipeline(ids))
        second = await repo.save(replace(first, name="Renamed", sources=(PipelineSource(ids[0], "Only"),)))
        got = await repo.get(first.id)
        assert got.name == "Renamed" and [s.label for s in got.sources] == ["Only"]
        assert second.version != first.version == first.version
        assert len([p for p in await repo.list() if p.id == first.id]) == 1
    _in_rolled_back_tx(t)


def test_slug_taken_and_unknown_index():
    async def t(repo, _conn, ids):
        first = await repo.save(_pipeline(ids))
        with pytest.raises(SlugTaken):
            await repo.save(_pipeline(ids, slug=first.slug))
        with pytest.raises(InvalidPipeline) as e:
            await repo.save(_pipeline(ids, sources=(PipelineSource("nope00000000", "X"),)))
        assert "nope00000000" in e.value.errors[0]
        assert await repo.get(first.id) is not None          # earlier failures rolled back cleanly
    _in_rolled_back_tx(t)


def test_delete_and_index_deletion_cascades():
    async def t(repo, conn, ids):
        p = await repo.save(_pipeline(ids))
        await conn.execute("DELETE FROM indexes WHERE id = $1", ids[1])
        assert [s.index_id for s in (await repo.get(p.id)).sources] == [ids[0]]
        assert await repo.delete(p.id) is True
        assert await repo.delete(p.id) is False
        assert await repo.get(p.id) is None
    _in_rolled_back_tx(t)


def test_settings_json_tolerates_old_and_unknown_keys():
    s = settings_from_json('{"merge_strategy": "interleave", "retired_option": 1}')
    assert s == PipelineSettings(merge_strategy="interleave")


def test_equal_positions_load_in_the_same_order_every_time():
    async def t(repo, conn, ids):
        p = await repo.save(_pipeline(ids, sources=(PipelineSource(ids[1], "B", 0),
                                                    PipelineSource(ids[0], "A", 0))))
        expected = sorted(ids)                      # ties fall back to index_id
        for _ in range(3):
            assert [s.index_id for s in (await repo.get(p.id)).sources] == expected
            assert [s.index_id for s in next(x for x in await repo.list() if x.id == p.id).sources] == expected
    _in_rolled_back_tx(t)
