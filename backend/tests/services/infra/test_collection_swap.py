# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Rebuild into a replacement collection + alias switch (fake Typesense)."""
from __future__ import annotations

import pytest

from isp.routers import batch_ingest
from isp.services.infra import collection_swap as cs
from isp.services.infra import typesense_client as ts


class FakeTS:
    """Physical collections and aliases, with Typesense's name resolution."""

    def __init__(self, physical=(), aliases=None):
        self.physical = set(physical)
        self.aliases = dict(aliases or {})
        self.linked: dict[str, list[str]] = {}

    def install(self, mp):
        mp.setattr(ts, "alias_target", lambda i: self.aliases.get(ts.collection_name(i)))
        mp.setattr(ts, "point_alias", self._point_alias)
        mp.setattr(ts, "has_physical", lambda n: n in self.physical)
        mp.setattr(ts, "delete_physical", lambda n: self.physical.discard(n))
        mp.setattr(ts, "versioned_collections", lambda i: sorted(
            (n for n in self.physical if n.startswith(ts.collection_name(i) + ts.VERSION_SEP)),
            key=lambda n: int(n.rsplit("__v", 1)[1])))
        mp.setattr(ts, "create_collection", lambda i, vec_dim=None: self.physical.add(ts.collection_name(i)))
        mp.setattr(cs, "copy_settings", lambda i, st: None)
        return self

    def _point_alias(self, idx, physical):
        name = ts.collection_name(idx)
        if name in self.physical:                 # Typesense: alias can't take a collection's name
            raise RuntimeError(f"Name `{name}` conflicts with an existing collection name.")
        self.aliases[name] = physical

    def serving(self, idx):
        """What a search on isp_{idx} reads: a physical collection wins over an alias."""
        name = ts.collection_name(idx)
        return name if name in self.physical else self.aliases.get(name)


def test_first_rebuild_of_an_old_index_has_no_gap(monkeypatch):
    fake = FakeTS(physical={"isp_a"}).install(monkeypatch)
    staging = cs.begin("a", 1024)
    assert staging == "a__v1" and fake.serving("a") == "isp_a"      # still the old one while building
    cs.switch("a", staging)
    assert fake.serving("a") == "isp_a__v1" and fake.physical == {"isp_a__v1"}


def test_previous_version_deleted_by_default(monkeypatch):
    fake = FakeTS(physical={"isp_a__v1"}, aliases={"isp_a": "isp_a__v1"}).install(monkeypatch)
    assert cs.switch("a", cs.begin("a", None)) is None
    assert fake.physical == {"isp_a__v2"} and fake.serving("a") == "isp_a__v2"


def test_keep_previous_allows_rollback(monkeypatch):
    monkeypatch.setenv(cs.KEEP_PREVIOUS_ENV, "1")
    fake = FakeTS(physical={"isp_a__v1"}, aliases={"isp_a": "isp_a__v1"}).install(monkeypatch)
    assert cs.switch("a", cs.begin("a", None)) == "isp_a__v1"
    assert cs.switch("a", cs.begin("a", None)) == "isp_a__v2"       # one previous version at most
    assert fake.physical == {"isp_a__v2", "isp_a__v3"}
    assert cs.rollback("a") == "isp_a__v2"
    assert fake.serving("a") == "isp_a__v2" and fake.physical == {"isp_a__v2"}
    with pytest.raises(LookupError):
        cs.rollback("a")


def test_leftovers_of_a_failed_rebuild_are_removed(monkeypatch):
    fake = FakeTS(physical={"isp_a__v1", "isp_a__v2"}, aliases={"isp_a": "isp_a__v1"}).install(monkeypatch)
    assert cs.begin("a", None) == "a__v2"                           # v2 was unfinished: rebuilt fresh
    assert fake.physical == {"isp_a__v1", "isp_a__v2"}


def test_discard_leaves_the_live_collection(monkeypatch):
    fake = FakeTS(physical={"isp_a"}).install(monkeypatch)
    cs.discard(cs.begin("a", None))
    assert fake.physical == {"isp_a"} and fake.serving("a") == "isp_a"


def test_live_collections_hide_versions(monkeypatch):
    class Aliases:
        def retrieve(self):
            return {"aliases": [{"name": "isp_a", "collection_name": "isp_a__v2"}]}

    class Client:
        aliases = Aliases()

    monkeypatch.setattr(ts, "get_client", lambda: Client())
    monkeypatch.setattr(ts, "list_all_collections", lambda: [
        {"name": "isp_a__v2"}, {"name": "isp_a__v1"}, {"name": "isp_b"}, {"name": "catalog"}])
    assert ts.live_isp_collections() == ["isp_a", "isp_b"]


# ── rebatch ──────────────────────────────────────────────────────────────────

async def _pages(*pages):
    for p in pages:
        yield p


async def test_rebatch_bounds_count_and_bytes():
    small = [{"id": str(i), "content": "x" * 10} for i in range(7)]
    out = [b async for b in batch_ingest.rebatch(_pages(small[:4], small[4:]), max_docs=3, max_bytes=10_000)]
    assert [len(b) for b in out] == [3, 3, 1]

    big = [{"id": str(i), "content": "x" * 600} for i in range(5)]
    out = [b async for b in batch_ingest.rebatch(_pages(big), max_docs=100, max_bytes=1300)]
    assert [len(b) for b in out] == [2, 2, 1]

    huge = [{"id": "h", "content": "x" * 5000}, {"id": "s", "content": "y"}]
    out = [b async for b in batch_ingest.rebatch(_pages(huge), max_docs=100, max_bytes=1000)]
    assert [len(b) for b in out] == [1, 1]                          # an oversized doc is its own batch


# ── Review fixes: failure safety ─────────────────────────────────────────────

def test_alias_lookup_failure_never_deletes_anything(monkeypatch):
    """A connection error must not read as "no alias" (which made the live version look unfinished)."""
    fake = FakeTS(physical={"isp_a__v1", "isp_a__v2"}, aliases={"isp_a": "isp_a__v2"}).install(monkeypatch)

    def down(_i):
        raise ConnectionError("typesense unreachable")

    monkeypatch.setattr(ts, "alias_target", down)
    with pytest.raises(ConnectionError):
        cs.begin("a", None)
    with pytest.raises(ConnectionError):
        cs.switch("a", "a__v3")
    assert fake.physical == {"isp_a__v1", "isp_a__v2"}


def test_typesense_lookups_raise_unless_not_found(monkeypatch):
    import typesense.exceptions

    class Missing:
        def retrieve(self):
            raise typesense.exceptions.ObjectNotFound("404")

    class Down:
        def retrieve(self):
            raise ConnectionError("down")

    class Client:
        def __init__(self, obj):
            self.aliases = {"isp_a": obj}
            self.collections = {"isp_a": obj}

    monkeypatch.setattr(ts, "get_client", lambda: Client(Missing()))
    assert ts.alias_target("a") is None and ts.has_physical("isp_a") is False
    monkeypatch.setattr(ts, "get_client", lambda: Client(Down()))
    with pytest.raises(ConnectionError):
        ts.alias_target("a")
    with pytest.raises(ConnectionError):
        ts.has_physical("isp_a")


def test_failed_first_alias_restores_a_physical_collection(monkeypatch):
    """Legacy isp_a is deleted to free the name; if the alias still can't be made,
    isp_a comes back as a copy of the finished rebuild — never no collection."""
    fake = FakeTS(physical={"isp_a"}).install(monkeypatch)
    copies = []

    def broken_alias(_i, _p):
        raise RuntimeError("alias create failed")

    def copy(src, dst):
        copies.append((src, dst))
        fake.physical.add(dst)
        return 10

    monkeypatch.setattr(ts, "point_alias", broken_alias)
    monkeypatch.setattr(ts, "copy_collection", copy)
    monkeypatch.setattr(cs.time, "sleep", lambda _s: None)
    staging = cs.begin("a", None)
    cs.switch("a", staging)
    assert copies == [("isp_a__v1", "isp_a")]
    assert fake.physical == {"isp_a"} and fake.serving("a") == "isp_a"


def test_alias_is_retried_before_giving_up(monkeypatch):
    fake = FakeTS(physical={"isp_a"}).install(monkeypatch)
    calls = {"n": 0}
    real = fake._point_alias

    def flaky(i, p):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("blip")
        real(i, p)

    monkeypatch.setattr(ts, "point_alias", flaky)
    monkeypatch.setattr(cs.time, "sleep", lambda _s: None)
    cs.switch("a", cs.begin("a", None))
    assert fake.serving("a") == "isp_a__v1" and calls["n"] == 3


async def test_rebuild_with_a_rejected_document_keeps_the_live_index(monkeypatch):
    from types import SimpleNamespace
    from isp.models import IngestStatus
    from isp.routers import indexes as ix

    swaps = []
    monkeypatch.setattr(batch_ingest.collection_swap, "begin", lambda i, _d: "a__v2")
    monkeypatch.setattr(batch_ingest.collection_swap, "discard", lambda st: swaps.append(("discard", st)))
    monkeypatch.setattr(batch_ingest.collection_swap, "switch", lambda i, st: swaps.append(("switch", st)))

    async def nothing(*_a, **_k):
        return None

    async def embed(_d, _m):
        return None

    monkeypatch.setattr(batch_ingest.index_service, "set_status", nothing)
    monkeypatch.setattr(ix, "_embed_in_place", embed)
    monkeypatch.setattr(ix, "_upsert", lambda _t, docs, _p, **_k: 1)        # 1 of 2 written

    async def fill(writer):
        await writer.write([{"id": "1", "title": "A", "content": "a"}, {"id": "2", "title": "B", "content": "b"}])

    s = IngestStatus(index_id="a")
    with pytest.raises(RuntimeError, match="1 of 2 documents could not be indexed"):
        await batch_ingest.rebuild_into_replacement(
            "a", SimpleNamespace(id="a", field_config=[]), vec_dim=None, plan=None, ext_records=[],
            static_fields=None, model="m", status=s, fill=fill, empty_message="empty")
    assert swaps == [("discard", "a__v2")]


async def test_rebuild_missing_manual_documents_keeps_the_live_index(monkeypatch):
    from types import SimpleNamespace
    from isp.models import IngestStatus
    from isp.routers import indexes as ix

    swaps = []
    monkeypatch.setattr(batch_ingest.collection_swap, "begin", lambda i, _d: "a__v2")
    monkeypatch.setattr(batch_ingest.collection_swap, "discard", lambda st: swaps.append(("discard", st)))
    monkeypatch.setattr(batch_ingest.collection_swap, "switch", lambda i, st: swaps.append(("switch", st)))

    async def nothing(*_a, **_k):
        return None

    async def embed(_d, _m):
        return None

    async def manual_items(_i):
        return [("manual-1", {}), ("manual-2", {})]

    async def get_index(_i):
        return SimpleNamespace(id="a", embed_model="m")

    async def prepared(_meta, items, _plan):
        return [{"id": i} for i, _ in items]

    upserts = {"n": 0}

    def upsert(_t, docs, _p, **_k):
        upserts["n"] += 1
        return len(docs) if upserts["n"] == 1 else 1        # connector docs ok; 1 of 2 manual docs

    monkeypatch.setattr(batch_ingest.index_service, "set_status", nothing)
    monkeypatch.setattr(ix, "_embed_in_place", embed)
    monkeypatch.setattr(ix, "_upsert", upsert)
    monkeypatch.setattr(ix.manual_docs, "list_for_index", manual_items)
    monkeypatch.setattr(ix.index_service, "get_index", get_index)
    monkeypatch.setattr(ix, "_prepare_manual_docs", prepared)

    async def fill(writer):
        await writer.write([{"id": "1", "title": "A", "content": "a"}])

    with pytest.raises(RuntimeError, match="manual documents"):
        await batch_ingest.rebuild_into_replacement(
            "a", SimpleNamespace(id="a", field_config=[]), vec_dim=None, plan=None, ext_records=[],
            static_fields=None, model="m", status=IngestStatus(index_id="a"), fill=fill, empty_message="empty")
    assert swaps == [("discard", "a__v2")]


def test_incomplete_recovery_copy_keeps_the_complete_rebuild(monkeypatch):
    """A copy with a rejected document must not replace the rebuild, nor serve half a catalogue."""
    fake = FakeTS(physical={"isp_a"}).install(monkeypatch)

    def broken_alias(_i, _p):
        raise RuntimeError("alias create failed")

    def partial_copy(src, dst):
        fake.physical.add(dst)
        raise RuntimeError(f"Only 1 of 2 documents copied from {src} to {dst}")

    monkeypatch.setattr(ts, "point_alias", broken_alias)
    monkeypatch.setattr(ts, "copy_collection", partial_copy)
    monkeypatch.setattr(cs.time, "sleep", lambda _s: None)
    staging = cs.begin("a", None)
    with pytest.raises(RuntimeError, match="complete rebuild is kept as isp_a__v1"):
        cs.switch("a", staging)
    assert fake.physical == {"isp_a__v1"}              # partial isp_a removed, rebuild kept
    # The next rebuild must not clean the kept copy up as an "unfinished" leftover.
    assert cs.begin("a", None) == "a__v2"
    assert "isp_a__v1" in fake.physical


def test_copy_collection_raises_when_a_document_is_rejected(monkeypatch):
    class Docs:
        def export(self):
            return '{"id": "1"}\n{"id": "2"}'

        def import_(self, docs, _params):
            return [{"success": True}, {"success": False, "error": "bad field"}]

    class Coll:
        documents = Docs()

        def retrieve(self):
            return {"fields": [{"name": "title", "type": "string"}]}

    class Collections(dict):
        def create(self, _schema):
            return None

    class Client:
        collections = Collections({"src": Coll(), "dst": Coll()})

    monkeypatch.setattr(ts, "get_client", lambda: Client())
    with pytest.raises(RuntimeError, match="Only 1 of 2"):
        ts.copy_collection("src", "dst")
