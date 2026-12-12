# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Browse on a collection without `aliases` keeps the editorial sort."""
from isp.services.infra import typesense_client as tc


class _Docs:
    def __init__(self, calls):
        self.calls = calls

    def search(self, params):
        self.calls.append(params)
        if "aliases" in params["query_by"].split(","):
            raise Exception("Could not find a field named `aliases` in the schema.")
        return {"found": 2, "hits": [
            {"document": {"id": "a", "title": "Kiwi"}},
            {"document": {"id": "b", "title": "Sofa", "is_featured": True}},
        ]}


class _Client:
    def __init__(self, calls):
        self.collections = {tc.collection_name("idx"): type("C", (), {"documents": _Docs(calls)})()}


def test_browse_retry_without_aliases_keeps_featured_sort(monkeypatch):
    calls: list[dict] = []
    monkeypatch.setattr(tc, "get_client", lambda: _Client(calls))

    tc.search_documents("idx", "", "lexical", 1, 10)

    assert len(calls) == 2
    retry = calls[1]
    assert "aliases" not in retry["query_by"].split(",")
    assert retry["sort_by"] == tc.BROWSE_SORT
    assert calls[0]["sort_by"] == tc.BROWSE_SORT
