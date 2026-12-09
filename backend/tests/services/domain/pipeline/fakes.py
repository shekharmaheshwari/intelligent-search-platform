# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""In-memory fakes for the pipeline ports, shared by domain and router tests."""
import asyncio
import uuid
from dataclasses import replace

from isp.services.domain.pipeline.errors import SlugTaken
from isp.services.domain.pipeline.models import SourceQuery, SourceResult


class FakeRepo:
    def __init__(self, *pipelines):
        self.items = {p.id: p for p in pipelines}

    async def get(self, ref):
        return self.items.get(ref) or next((p for p in self.items.values() if p.slug == ref), None)

    async def list(self):
        return list(self.items.values())

    async def save(self, p):
        if any(o.slug == p.slug and o.id != p.id for o in self.items.values()):
            raise SlugTaken(p.slug)
        p = replace(p, version=uuid.uuid4().hex)
        self.items[p.id] = p
        return p

    async def delete(self, pid):
        return self.items.pop(pid, None) is not None


class FakeSearcher:
    """Each source has N docs ``<id>-0 .. <id>-N``; records every query."""
    def __init__(self, sizes, fields=None, fail=()):
        self.sizes, self.fail, self.calls = sizes, set(fail), []
        self.fields = fields or {i: {"brand", "price"} for i in sizes}

    async def search(self, index_id, q: SourceQuery):
        self.calls.append((index_id, q))
        if index_id in self.fail:
            raise RuntimeError("boom")
        n = self.sizes[index_id]
        start = (q.page - 1) * q.per_page
        ids = [f"{index_id}-{i}" for i in range(n)][start:start + q.per_page]
        return SourceResult(
            index_id=index_id, found=n,
            hits=tuple({"document": {"id": d, "name": d.upper(), "title": d}} for d in ids),
            facet_counts=({"field_name": "brand", "counts": [{"value": index_id, "count": n}]},))

    async def filterable_fields(self, index_id):
        if index_id not in self.fields:
            raise LookupError(f"Index '{index_id}' not found")
        return self.fields[index_id]


class SchemaFailingSearcher(FakeSearcher):
    """``filterable_fields`` raises for some sources and hangs for others."""
    def __init__(self, *a, broken=(), hanging=(), **kw):
        super().__init__(*a, **kw)
        self.broken, self.hanging = set(broken), set(hanging)

    async def filterable_fields(self, index_id):
        if index_id in self.broken:
            raise ConnectionError("schema lookup failed")
        if index_id in self.hanging:
            await asyncio.sleep(10)
        return await super().filterable_fields(index_id)


class FakeCache:
    def __init__(self):
        self.store = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value, ttl_s):
        self.store[key] = value
