# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Product page API config: which fields are offered, kept and returned."""
from __future__ import annotations

import json

from isp.services.domain import pdp_config as pc

DOC = {
    "id": "gp-1", "title": "Blue planter", "url": "https://x/p/1", "vec": [0.1, 0.2],
    "indexed_at": 1, "popularity": 9, "chunk_count": 1, "img_vec": [1.0], "_secret": "s",
    "price": 24.99,
    "metadata": json.dumps({"price": 1.0, "brand": "Terra", "images": ["a", "b", "c", "d"],
                            "supplier_cost": 11.2, "empty": ""}),
}


def test_flatten_prefers_top_level_over_metadata():
    flat = pc.flatten(DOC)
    assert flat["price"] == 24.99
    assert flat["brand"] == "Terra"
    assert "metadata" not in flat


def test_bad_metadata_is_ignored():
    assert pc.flatten({"id": "1", "metadata": "not json"}) == {"id": "1"}
    assert pc.parse_metadata({"metadata": "[1, 2]"}) == {}


def test_discover_leaves_out_internal_id_and_empty_fields():
    names = [f["name"] for f in pc.discover_fields([DOC])]
    assert set(names) == {"title", "url", "price", "brand", "images", "supplier_cost"}
    images = next(f for f in pc.discover_fields([DOC]) if f["name"] == "images")
    assert images == {"name": "images", "type": "list", "sample": "a, b, c (+1 more)"}


def test_normalise_drops_bad_duplicate_and_internal_fields():
    cfg = pc.normalise({"enabled": 1, "extra": True, "fields": [
        {"name": "title", "label": "  Name ", "enabled": True},
        {"name": "title", "enabled": False},
        {"name": "vec", "enabled": True},
        {"name": "id", "enabled": True},
        {"name": "compare_at_price", "enabled": 0},
        "junk", {"label": "no name"},
    ]})
    assert cfg == {"enabled": True, "fields": [
        {"name": "title", "label": "Name", "enabled": True},
        {"name": "compare_at_price", "label": "Compare at price", "enabled": False},
    ]}
    assert pc.normalise(None) == {"enabled": False, "fields": []}


def test_first_visit_pre_ticks_common_product_fields_only():
    rows = pc.merge_with_discovered(pc.normalise({}), pc.discover_fields([DOC]))
    on = {r["name"] for r in rows if r["enabled"]}
    assert on == {"title", "url", "price", "brand", "images"}


def test_saved_order_kept_new_fields_off_and_gone_fields_flagged():
    saved = pc.normalise({"fields": [
        {"name": "price", "label": "Price", "enabled": True},
        {"name": "old_field", "label": "Old", "enabled": True},
    ]})
    rows = pc.merge_with_discovered(saved, pc.discover_fields([DOC]))
    assert [r["name"] for r in rows[:2]] == ["price", "old_field"]
    assert rows[1]["missing"] is True
    assert all(not r["enabled"] for r in rows[2:])


def test_trim_returns_id_and_enabled_fields_only():
    cfg = {"enabled": True, "fields": [
        {"name": "title", "label": "Name", "enabled": True},
        {"name": "brand", "label": "Brand", "enabled": True},
        {"name": "supplier_cost", "label": "Cost", "enabled": False},
        {"name": "not_on_doc", "label": "X", "enabled": True},
    ]}
    assert pc.trim(DOC, cfg) == {"id": "gp-1", "title": "Blue planter", "brand": "Terra"}
    assert pc.labels(cfg) == {"title": "Name", "brand": "Brand", "not_on_doc": "X"}


def test_trim_never_returns_internal_fields_even_if_stored_enabled():
    raw = {"enabled": True, "fields": [{"name": "vec", "enabled": True}, {"name": "_secret", "enabled": True}]}
    assert pc.trim(DOC, raw) == {"id": "gp-1"}
