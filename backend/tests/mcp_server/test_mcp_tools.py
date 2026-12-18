"""Unit tests for the MCP tool logic (no MCP client, no database)."""
import types
from unittest import mock

import pytest

from isp.mcp_server import tools


def _meta(external=False):
    return types.SimpleNamespace(id="idx1", name="Demo Store", description="Products",
                                 doc_count=3, is_external=external)


def test_slim_drops_internal_fields_vectors_and_duplicate_content():
    doc = {"id": "8", "title": "Dior J'adore", "price": 89.99, "vec": [0.1] * 32,
           "metadata": "{}", "indexed_at": 1, "description": "Floral", "content": "Floral",
           "_score": 3, "empty": ""}
    assert tools.slim(doc, 200) == {"id": "8", "title": "Dior J'adore", "price": 89.99,
                                    "description": "Floral"}


def test_slim_shortens_long_text():
    out = tools.slim({"id": "1", "content": "x" * 500}, 200)
    assert len(out["content"]) == 201 and out["content"].endswith("…")


async def test_search_passes_filters_and_caps_limit():
    seen = {}

    async def run_search(meta, req, exclude_vec=False):
        seen.update(q=req.q, filters=req.filters, per_page=req.per_page, exclude_vec=exclude_vec)
        return {"found": 1, "hits": [{"document": {"id": "8", "title": "Dior", "vec": [0.0] * 32}}]}

    with mock.patch.object(tools.search_service, "run_search", run_search), \
         mock.patch.object(tools, "_filterable_fields", lambda meta: {"category", "brand"}):
        out = await tools.search(_meta(), "perfume", {"category": "fragrances"}, limit=99)
    assert seen == {"q": "perfume", "filters": {"category": ["fragrances"]},
                    "per_page": tools.MAX_RESULTS, "exclude_vec": True}
    assert out["results"] == [{"id": "8", "title": "Dior"}]
    assert out["found"] == 1


async def test_search_rejects_unknown_filter_with_hint():
    with mock.patch.object(tools, "_filterable_fields", lambda meta: {"category"}):
        with pytest.raises(tools.ToolError, match="Unknown filter field\\(s\\): colour.*category"):
            await tools.search(_meta(), "shoes", {"colour": ["red"]})


async def test_empty_query_browses():
    async def run_search(meta, req, exclude_vec=False):
        assert req.q == "*"
        return {"found": 0, "hits": []}

    with mock.patch.object(tools.search_service, "run_search", run_search):
        assert (await tools.search(_meta(), "  "))["results"] == []


async def test_get_document_not_found_is_a_clear_error():
    with mock.patch.object(tools.ts, "retrieve_document", lambda col, i: None):
        with pytest.raises(tools.ToolError, match="No document with id 'nope'"):
            await tools.get_document(_meta(), "nope")


async def test_get_document_refused_for_external_index():
    with pytest.raises(tools.ToolError, match="external"):
        await tools.get_document(_meta(external=True), "1")


async def test_compare_lines_up_fields_and_lists_differences():
    docs = {"1": {"id": "1", "title": "A", "price": 10, "brand": "X"},
            "2": {"id": "2", "title": "B", "price": 10, "brand": "Y", "stock": 3}}
    with mock.patch.object(tools.ts, "retrieve_document", lambda col, i: docs.get(i)):
        out = await tools.compare(_meta(), ["1", "2", "1"])
    assert out["ids"] == ["1", "2"]
    assert out["fields"]["price"] == [10, 10]
    assert out["fields"]["stock"] == [None, 3]
    assert set(out["fields_that_differ"]) == {"title", "brand", "stock"}


async def test_compare_needs_two_to_five_ids():
    with pytest.raises(tools.ToolError, match="between 2 and 5"):
        await tools.compare(_meta(), ["1"])


async def test_list_filters_caps_values():
    facets = {"brand": [{"value": f"b{i}", "count": 1} for i in range(40)]}
    with mock.patch.object(tools.ts, "get_facet_fields", lambda i: ["brand", "source_type"]), \
         mock.patch.object(tools.ts, "get_facets", lambda i, f: facets):
        out = await tools.list_filters(_meta())
    assert len(out["filters"]["brand"]) == tools.MAX_FACET_VALUES


def test_slim_lifts_business_fields_from_metadata_with_top_level_precedence():
    doc = {"id": "p1", "title": "Phone", "content": "A phone", "price": 199,
           "metadata": '{"price": 249, "stock": 3, "specs": {"ram": "8 GB"}, "vec": [0.1]}'}
    out = tools.slim(doc, 200)
    assert out["price"] == 199                    # top-level wins
    assert out["stock"] == 3 and out["specs"] == {"ram": "8 GB"}
    assert "metadata" not in out and "vec" not in out


def test_slim_reads_metadata_dict_and_shortens_nested_text():
    out = tools.slim({"id": "p1", "title": "",
                      "metadata": {"title": "From metadata", "notes": ["x" * 500]}}, 50)
    assert out["title"] == "From metadata"        # empty top-level value does not hide metadata
    assert len(out["notes"][0]) == 51


def test_slim_ignores_bad_metadata():
    assert tools.slim({"id": "p1", "metadata": "{not json"}, 200) == {"id": "p1"}
