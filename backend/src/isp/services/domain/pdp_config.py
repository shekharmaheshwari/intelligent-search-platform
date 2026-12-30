# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Product details page (PDP) settings for one index: pure logic, no I/O.

An index's ``pdp_config`` says which fields the public product API returns:

    {"enabled": bool, "fields": [{"name": str, "label": str, "enabled": bool}, ...]}

A document's fields are its top-level keys plus the keys inside its
``metadata`` JSON (connectors keep rich catalogue data there). Top-level wins
when both have a key, the same rule Site Builder cards use.

Fields that are off are never sent. Internal fields (embeddings, chunk and
image-index bookkeeping, editorial boosts) are never offered or sent.
"""
from __future__ import annotations

import json
from typing import Any

from isp.services.domain import chunking

# Always returned, so a storefront can link back to the product.
ID_FIELD = "id"

# Never offered or returned: vectors, bookkeeping and editorial signals.
_INTERNAL = frozenset({
    "vec", "metadata", "indexed_at", "source_type", "popularity", "is_featured",
    "version_score", "boost_queries_equal", "boost_queries_contains",
    "img_vec", "img_ok",
}) | chunking.FIELD_NAMES

# Pre-ticked when an operator first opens the tab; everything else starts off.
_DEFAULT_ON = frozenset({
    "title", "name", "price", "compare_at_price", "currency", "image", "images",
    "image_url", "url", "description", "content", "brand", "vendor", "in_stock",
})

_MAX_LABEL = 60
_MAX_SAMPLE = 120


def is_internal(name: str) -> bool:
    """True for fields that must never leave the server."""
    return name in _INTERNAL or name.startswith("_") or name.endswith("_vec")


def parse_metadata(doc: dict) -> dict:
    """The document's ``metadata`` as a dict ({} when missing or not JSON)."""
    raw = doc.get("metadata")
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw:
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except ValueError:
            return {}
    return {}


def flatten(doc: dict) -> dict:
    """One flat view of a document: metadata keys, overlaid by top-level keys."""
    return {**parse_metadata(doc), **{k: v for k, v in doc.items() if k != "metadata"}}


def default_label(name: str) -> str:
    """``compare_at_price`` → ``Compare at price``."""
    words = name.replace("_", " ").replace("-", " ").split()
    return " ".join(words).capitalize() if words else name


def value_type(value: Any) -> str:
    """A short type name for the admin table."""
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "object"
    return "text"


def sample_text(value: Any) -> str:
    """A short, readable sample value."""
    if isinstance(value, list):
        text = ", ".join(str(v) for v in value[:3]) + (f" (+{len(value) - 3} more)" if len(value) > 3 else "")
    elif isinstance(value, dict):
        text = json.dumps(value)[:_MAX_SAMPLE]
    else:
        text = str(value)
    return text if len(text) <= _MAX_SAMPLE else text[: _MAX_SAMPLE - 1] + "…"


def discover_fields(docs: list[dict]) -> list[dict]:
    """
    Candidate fields from sample documents: name, type and a sample value,
    in first-seen order, with internal fields left out.
    """
    seen: dict[str, dict] = {}
    for doc in docs:
        for name, value in flatten(doc).items():
            if name == ID_FIELD or is_internal(name) or value in (None, "", [], {}):
                continue
            if name not in seen:
                seen[name] = {"name": name, "type": value_type(value), "sample": sample_text(value)}
    return list(seen.values())


def normalise(raw: dict | None) -> dict:
    """A clean config: known keys only, unique non-internal field names, labels trimmed."""
    raw = raw if isinstance(raw, dict) else {}
    fields, names = [], set()
    for f in raw.get("fields") or []:
        if not isinstance(f, dict):
            continue
        name = str(f.get("name") or "").strip()
        if not name or name == ID_FIELD or name in names or is_internal(name):
            continue
        names.add(name)
        label = str(f.get("label") or "").strip()[:_MAX_LABEL] or default_label(name)
        fields.append({"name": name, "label": label, "enabled": bool(f.get("enabled"))})
    return {"enabled": bool(raw.get("enabled")), "fields": fields}


def merge_with_discovered(saved: dict, discovered: list[dict]) -> list[dict]:
    """
    Rows for the admin table: every saved field (kept in its order), then fields
    the documents have that weren't saved yet, pre-ticked when they're common
    product fields and nothing has been saved before.
    """
    by_name = {d["name"]: d for d in discovered}
    first_time = not saved["fields"]
    rows = []
    for f in saved["fields"]:
        d = by_name.pop(f["name"], None)
        rows.append({**f, "type": d["type"] if d else "", "sample": d["sample"] if d else "", "missing": d is None})
    for d in by_name.values():
        rows.append({
            "name": d["name"], "label": default_label(d["name"]),
            "enabled": first_time and d["name"] in _DEFAULT_ON,
            "type": d["type"], "sample": d["sample"], "missing": False,
        })
    return rows


def enabled_fields(cfg: dict) -> list[dict]:
    """The fields the product API returns, in the operator's order."""
    return [f for f in normalise(cfg)["fields"] if f["enabled"]]


def trim(doc: dict, cfg: dict) -> dict:
    """The product as the public API returns it: ``id`` plus enabled fields that have a value."""
    flat = flatten(doc)
    out = {ID_FIELD: str(flat.get(ID_FIELD, ""))}
    for f in enabled_fields(cfg):
        if f["name"] in flat and not is_internal(f["name"]):
            out[f["name"]] = flat[f["name"]]
    return out


def labels(cfg: dict) -> dict:
    """Display labels of the enabled fields, keyed by field name."""
    return {f["name"]: f["label"] for f in enabled_fields(cfg)}
