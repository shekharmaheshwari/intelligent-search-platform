# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Characterisation tests for text search (/search and /search/public).

They pin the exact calls made to Typesense and the embedding service for each
search path, so moving the search logic out of the router cannot change
behaviour unnoticed. Typesense, embeddings and the learned boost are faked at
their module boundaries; nothing touches a network or database.
"""
import asyncio

import pytest
from fastapi import HTTPException

pytest.importorskip("redis")   # the routers package imports it

from isp.models import IndexMeta, SearchRequest
from isp.routers import search as search_router
from isp.services.domain import settings_service
from isp.services.domain.query_boost import serving as query_boost
from isp.services.infra import embedding_service
from isp.services.infra import typesense_client as ts

FIELDS = [
    {"name": "title", "type": "string"},
    {"name": "brand", "type": "string"},
    {"name": "price", "type": "float"},
    {"name": "in_stock", "type": "bool"},
]


def _meta(**kw) -> IndexMeta:
    base = dict(
        id="idx1", name="Phones", description="", created_at="2026-01-01",
        field_config=[
            {"name": "brand", "type": "string", "searchable": True},
            {"name": "price", "type": "float", "searchable": True},   # not a string: skipped
            {"name": "title", "type": "string", "searchable": True},  # always included anyway
        ],
    )
    base.update(kw)
    return IndexMeta(**base)


@pytest.fixture
def fake(monkeypatch):
    """Record every Typesense / embedding call; return canned results."""
    calls: list[tuple[str, tuple, dict]] = []
    st = {"meta": _meta(), "vec": [0.1, 0.2], "featured": ["f1"], "pages": None}

    def rec(name, result):
        def fn(*a, **k):
            calls.append((name, a, k))
            return result(*a, **k) if callable(result) else result
        return fn

    def search_documents(index_id, q, mode, page, per_page, **k):
        if st["pages"] is not None:   # full-scan browse: serve fixed pages
            hits = st["pages"][page - 1] if page <= len(st["pages"]) else []
            total = sum(len(p) for p in st["pages"])
            return {"hits": hits, "found": total, "page": page, "facet_counts": ["fc"] if page == 1 else []}
        return {"hits": [{"document": {"id": "lex"}}], "found": 1, "page": page}

    async def embed_query(text, model=None):
        calls.append(("embed_query", (text,), {"model": model}))
        return st["vec"]

    async def resolve_index(idx_id):
        return st["meta"] if idx_id in ("idx1", "phones") else None

    async def no_learned_boost(*a, **k):
        return {}

    monkeypatch.setattr(search_router, "_resolve_index", resolve_index)
    monkeypatch.setattr(ts, "search_documents", rec("search_documents", search_documents))
    monkeypatch.setattr(ts, "search_with_vec", rec("search_with_vec",
                        {"hits": [{"document": {"id": "hyb"}}], "found": 1, "page": 1}))
    monkeypatch.setattr(ts, "search_external", rec("search_external", {"hits": [
        {"document": {"id": "e1", "display": "Ext Phone", "description": "An external phone"}}],
        "found": 1, "page": 1}))
    monkeypatch.setattr(ts, "get_facet_fields", lambda _id: ["brand", "source_type", "in_stock"])
    monkeypatch.setattr(ts, "get_all_fields", lambda _id: FIELDS)
    monkeypatch.setattr(ts, "get_featured_doc_ids_for_query", lambda q, index_id=None: list(st["featured"]))
    monkeypatch.setattr(embedding_service, "embed_query", embed_query)
    monkeypatch.setattr(embedding_service, "get_current_model", lambda: "voyage-3")
    monkeypatch.setattr(query_boost, "resolve", no_learned_boost)
    monkeypatch.setattr(settings_service, "_customer_context_enabled", True)
    return {"calls": calls, "state": st}


def _run(public: bool, **req):
    fn = search_router.search_public if public else search_router.search
    return asyncio.run(fn("idx1", SearchRequest(**req)))


def _only(calls, name):
    found = [c for c in calls if c[0] == name]
    assert len(found) == 1, [c[0] for c in calls]
    return found[0]


def test_hybrid_query_calls_search_with_vec_with_exact_arguments(fake):
    out = _run(True, q="aurora phone", filters={"brand": ["Aurora", "Nova"], "price": ["799"]})
    assert out["hits"][0]["document"]["id"] == "hyb"
    _, args, kw = _only(fake["calls"], "search_with_vec")
    assert args == ("idx1", "aurora phone", [0.1, 0.2], 1, 10)
    assert kw == dict(
        version_boost=False,
        exclude_vec=True,
        post_rrf_hook=None,
        filter_by="brand:=[`Aurora`,`Nova`] && price:=[799]",
        pinned_hits=["f1"],
        query_by="title,content,aliases,brand",
        facet_fields=["brand", "in_stock"],
        embed_model="voyage-3",
        semantic_only=False,
        group_chunks=False,
    )
    assert _only(fake["calls"], "embed_query")[2] == {"model": "voyage-3"}


def test_admin_search_keeps_vectors(fake):
    _run(False, q="aurora")
    assert _only(fake["calls"], "search_with_vec")[2]["exclude_vec"] is False


def test_semantic_mode_sets_semantic_only(fake):
    _run(True, q="aurora", mode="semantic")
    assert _only(fake["calls"], "search_with_vec")[2]["semantic_only"] is True


def test_lexical_mode_uses_search_documents_without_embedding(fake):
    _run(True, q="aurora", mode="lexical", page=2, per_page=5)
    _, args, kw = _only(fake["calls"], "search_documents")
    assert args == ("idx1", "aurora", "lexical", 2, 5)
    assert kw == dict(exclude_vec=True, post_rrf_hook=None, filter_by=None, pinned_hits=["f1"],
                      query_by="title,content,aliases,brand", facet_fields=["brand", "in_stock"],
                      group_chunks=False)
    assert not [c for c in fake["calls"] if c[0] == "embed_query"]


def test_hybrid_falls_back_to_lexical_when_embedding_is_empty(fake):
    fake["state"]["vec"] = None
    _run(True, q="aurora")
    assert _only(fake["calls"], "search_documents")[1][2] == "lexical"
    assert not [c for c in fake["calls"] if c[0] == "search_with_vec"]


def test_browse_skips_embedding_and_featured_hits(fake):
    _run(True, q="*")
    _, _, kw = _only(fake["calls"], "search_documents")
    assert kw["pinned_hits"] is None
    assert not [c for c in fake["calls"] if c[0] == "embed_query"]


def test_caller_pinned_hits_win_over_featured(fake):
    _run(True, q="aurora", pinned_hits=["p1", "p2"])
    assert _only(fake["calls"], "search_with_vec")[2]["pinned_hits"] == ["p1", "p2"]


def test_empty_filter_values_are_ignored(fake):
    _run(True, q="aurora", filters={"brand": []})
    assert _only(fake["calls"], "search_with_vec")[2]["filter_by"] is None


def test_external_index_uses_search_external_and_maps_documents(fake):
    fake["state"]["meta"] = _meta(is_external=True, external_collection="catalog",
                                  external_filter="type:=device", external_query_by="display")
    out = _run(True, q="aurora", page=1, per_page=3)
    _, args, kw = _only(fake["calls"], "search_external")
    assert args == ("catalog", "aurora", "type:=device", "display", [0.1, 0.2], 1, 3)
    assert kw == {"exclude_vec": True, "post_rrf_hook": None}
    doc = out["hits"][0]["document"]
    assert (doc["title"], doc["content"]) == ("Ext Phone", "An external phone")
    assert out["found"] == 1


def test_personalised_browse_scans_pages_reranks_and_paginates(fake, monkeypatch):
    fake["state"]["meta"] = _meta(boost_rules=[{"any": "rule"}])
    fake["state"]["pages"] = [[{"document": {"id": f"d{i}"}} for i in range(3)]]

    def boost_d2(scores, all_docs, rules, query=""):
        scores["d2"] += 1.0   # push the last item to the top

    monkeypatch.setattr(ts, "apply_boost_rules", boost_d2)
    out = _run(True, q="", per_page=2, page=1)
    assert [h["document"]["id"] for h in out["hits"]] == ["d2", "d0"]
    assert (out["found"], out["page"]) == (3, 1)
    first = [c for c in fake["calls"] if c[0] == "search_documents"][0]
    assert first[1] == ("idx1", "", "lexical", 1, 250)
    assert first[2]["facet_fields"] == ["brand", "in_stock"]

    out2 = _run(True, q="", per_page=2, page=2)
    assert [h["document"]["id"] for h in out2["hits"]] == ["d1"]


def test_personalised_browse_keeps_facets_across_pages(fake):
    # More hits than one Typesense page: facets are asked for on page 1 only,
    # and must survive the later pages (they used to come back empty).
    fake["state"]["meta"] = _meta(boost_rules=[{"any": "rule"}])
    fake["state"]["pages"] = [[{"document": {"id": f"a{i}"}} for i in range(3)],
                              [{"document": {"id": f"b{i}"}} for i in range(2)]]
    out = _run(True, q="", per_page=2, page=1)
    assert [c[1][3] for c in fake["calls"] if c[0] == "search_documents"] == [1, 2]   # scanned both pages
    assert out["found"] == 5
    assert out["facet_counts"] == ["fc"]


def test_unknown_index_is_404(fake):
    with pytest.raises(HTTPException) as e:
        asyncio.run(search_router.search_public("nope", SearchRequest(q="x")))
    assert e.value.status_code == 404


# ── Decoupling guards ────────────────────────────────────────────────────────

def test_search_service_runs_without_the_router(fake):
    """Callers with an already-loaded index (e.g. pipelines) use the service directly."""
    from isp.services.domain import search_service
    out = asyncio.run(search_service.run_search(fake["state"]["meta"], SearchRequest(q="aurora"),
                                                exclude_vec=True))
    assert out["hits"][0]["document"]["id"] == "hyb"


def test_typesense_calls_do_not_block_the_event_loop(fake, monkeypatch):
    """The Typesense client is synchronous; searches of several indexes must overlap."""
    import time

    from isp.services.domain import search_service

    def slow_search(*a, **k):
        time.sleep(0.3)
        return {"hits": [], "found": 0, "page": 1}
    monkeypatch.setattr(ts, "search_with_vec", slow_search)

    async def three_at_once():
        req = SearchRequest(q="aurora")
        await asyncio.gather(*(search_service.run_search(fake["state"]["meta"], req) for _ in range(3)))
    start = time.perf_counter()
    asyncio.run(three_at_once())
    assert time.perf_counter() - start < 0.6          # one after another would take ≥ 0.9 s


@pytest.mark.parametrize("module", ["isp.services.domain.search_service",
                                    "isp.services.domain.external_results"])
def test_domain_modules_do_not_import_routers(module):
    import subprocess, sys
    code = (f"import sys, {module}; "
            "bad = [m for m in sys.modules if m.startswith('isp.routers')]; "
            "print(bad); sys.exit(1 if bad else 0)")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
