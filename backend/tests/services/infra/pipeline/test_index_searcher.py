# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""IndexSearcher with fake index lookup, search and schema calls."""
import asyncio

import pytest

from isp.models import IndexMeta
from isp.services.domain.pipeline.models import SourceQuery
from isp.services.infra.pipeline.index_searcher import META_TTL_S, IndexSearcher


def _meta(index_id, external=False):
    return IndexMeta(id=index_id, name=index_id, description="", created_at="0", is_external=external)


class Fakes:
    def __init__(self):
        self.now = 0.0
        self.lookups, self.searches, self.schema_calls = [], [], []
        self.indexes = {"phones": _meta("phones"), "ext": _meta("ext", external=True)}

    async def get_index(self, index_id):
        self.lookups.append(index_id)
        return self.indexes.get(index_id)

    async def run_search(self, meta, req, *, exclude_vec):
        self.searches.append((meta.id, req, exclude_vec))
        return {"hits": [{"document": {"id": "d1"}}], "found": 7, "page": req.page,
                "facet_counts": [{"field_name": "brand", "counts": []}]}

    def facet_fields(self, index_id):
        self.schema_calls.append(index_id)
        return ["brand", "source_type", "parent_id", "in_stock"]

    def searcher(self):
        return IndexSearcher(self.get_index, self.run_search, self.facet_fields, clock=lambda: self.now)


def test_search_maps_query_and_result():
    f = Fakes()
    q = SourceQuery(q="case", page=2, per_page=120, mode="lexical", filters={"brand": ["A"]})
    r = asyncio.run(f.searcher().search("phones", q))
    (index_id, req, exclude_vec), = f.searches
    assert (index_id, req.q, req.page, req.per_page, req.mode, req.filters) == \
        ("phones", "case", 2, 120, "lexical", {"brand": ["A"]})   # above the shopper cap of 50
    assert exclude_vec is True
    assert (r.index_id, r.found, len(r.hits), r.facet_counts[0]["field_name"]) == ("phones", 7, 1, "brand")


@pytest.mark.parametrize("raw", [
    {"price": [{"value": "9", "count": 2}], "type": []},                      # index search's dict
    [{"field_name": "price", "counts": [{"value": "9", "count": 2}]},          # Typesense's list
     {"field_name": "type", "counts": []}],
])
def test_facets_come_back_in_one_shape(raw):
    f = Fakes()
    async def run_search(meta, req, *, exclude_vec):
        return {"hits": [], "found": 0, "facet_counts": raw}
    s = IndexSearcher(f.get_index, run_search, f.facet_fields, clock=lambda: f.now)
    r = asyncio.run(s.search("phones", SourceQuery(q="x")))
    assert r.facet_counts == ({"field_name": "price", "counts": [{"value": "9", "count": 2}]},
                              {"field_name": "type", "counts": []})


def test_unknown_index_raises_so_the_fan_out_marks_the_tab():
    with pytest.raises(LookupError):
        asyncio.run(Fakes().searcher().search("gone", SourceQuery(q="x")))


def test_filterable_fields_drop_system_fields_and_externals_have_none():
    f = Fakes()
    s = f.searcher()
    assert asyncio.run(s.filterable_fields("phones")) == {"brand", "in_stock"}
    assert asyncio.run(s.filterable_fields("ext")) == set()
    assert f.schema_calls == ["phones"]


def test_metadata_and_fields_are_cached_briefly():
    f = Fakes()
    s = f.searcher()

    async def twice():
        await s.search("phones", SourceQuery(q="x"))
        await s.filterable_fields("phones")
        await s.search("phones", SourceQuery(q="y"))
    asyncio.run(twice())
    assert f.lookups == ["phones"] and f.schema_calls == ["phones"]
    f.now = META_TTL_S + 1
    asyncio.run(s.search("phones", SourceQuery(q="z")))
    assert f.lookups == ["phones", "phones"]


def test_action_history_is_passed_to_the_index_search():
    f = Fakes()
    q = SourceQuery(q="", action_history=({"type": "cart", "item_id": "d1", "category": "phones"},))
    asyncio.run(f.searcher().search("phones", q))
    (_, req, _), = f.searches
    assert [(a.type, a.item_id, a.category) for a in req.action_history] == [("cart", "d1", "phones")]


def test_image_vector_runs_the_image_search_instead():
    f = Fakes()
    seen = []

    async def search_images(meta, index_id, query):
        seen.append((meta.id, index_id, query.image_vector))
        from isp.services.domain.pipeline.models import SourceResult
        return SourceResult(index_id=index_id, found=1)

    s = IndexSearcher(f.get_index, f.run_search, f.facet_fields, clock=lambda: f.now,
                      search_images=search_images)
    r = asyncio.run(s.search("phones", SourceQuery(q="", image_vector=(0.5,))))
    assert seen == [("phones", "phones", (0.5,))] and r.found == 1 and f.searches == []
