# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
suggestion_scope.py — per-index scoping for the shared ``search_suggestions`` collection.

Suggestions used to be scoped only by ``category`` (the index's intent_label).
Indexes that share a label — every Shopify shop is "product" — then saw each
other's phrases, and seeding one index deleted the others' suggestions.

Entries now carry an ``index_id``. Scoped reads, pins and deletes filter on it,
strictly: an ownerless entry written before this field existed is never served
to a scoped request, since it could belong to any index sharing the label.
Re-seeding replaces an index's own old catalog entries, and the nightly job
writes its popular queries per index; until then a scoped request falls back to
the index's own product titles (routers/catalog.py).

Never imports from routers/ or domain/.
"""
from __future__ import annotations

import logging

from isp.services.infra import typesense_client as ts

log = logging.getLogger(__name__)

COLLECTION = "search_suggestions"
FIELD = "index_id"


def _quoted(value: str) -> str:
    """Typesense filter value in backticks, so ids with ':' or ',' stay one token."""
    return "`" + str(value).replace("`", "") + "`"


def index_filter(index_id: str) -> str:
    return f"{FIELD}:={_quoted(index_id)}"


def ensure_index_field() -> None:
    """Add the optional ``index_id`` field to an existing collection. Idempotent."""
    try:
        col = ts.get_client().collections[COLLECTION]
        names = {f.get("name") for f in col.retrieve().get("fields", [])}
        if FIELD not in names:
            col.update({"fields": [{"name": FIELD, "type": "string", "optional": True}]})
            log.info("search_suggestions: added optional %s field", FIELD)
    except Exception:
        log.error("search_suggestions: could not add %s field — scoped requests get "
                  "no stored suggestions (only the index's own product titles)", FIELD, exc_info=True)


def catalog_boost_map(index_id: str) -> dict[str, int]:
    """{suggestion_id: boost} for this index's catalog entries (boosts survive re-seeding)."""
    result: dict[str, int] = {}
    page = 1
    while True:
        try:
            raw = ts.get_client().collections[COLLECTION].documents.search({
                "q": "*", "query_by": "query",
                "filter_by": f"type:=catalog && {index_filter(index_id)}",
                "per_page": 250, "page": page, "include_fields": "id,boost",
            })
        except Exception:
            log.error("catalog_boost_map failed: index_id=%s", index_id, exc_info=True)
            break
        hits = raw.get("hits", [])
        for hit in hits:
            doc = hit.get("document", {})
            if doc.get("id"):
                result[doc["id"]] = int(doc.get("boost") or 0)
        if len(hits) < 250:
            break
        page += 1
    return result


def delete_catalog(index_id: str) -> int:
    """Delete this index's catalog entries only — never another index's."""
    return ts.delete_from_collection(COLLECTION, f"type:=catalog && {index_filter(index_id)}")


def delete_ids(ids: list[str]) -> int:
    """Delete entries by id (used to retire this index's pre-scoping entries)."""
    if not ids:
        return 0
    return ts.delete_from_collection(COLLECTION, "id:[" + ",".join(_quoted(i) for i in ids) + "]")
