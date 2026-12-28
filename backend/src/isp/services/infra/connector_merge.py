# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Merge a connector config sent from a form onto the one already saved.

Forms only send what they edit, so a few things are always kept from the saved
connector: the Mapping tab's renames and overrides (``static_fields``,
``field_map``, ``value_map``), sitemap crawl parallelism, and REST ``auth``
when the form sends none. Used by Rebuild and by "Save connector".
"""
from __future__ import annotations

# Fields a connector form never sends; model defaults ({} or the default worker counts) must not win.
KEPT_FIELDS = ("static_fields", "field_map", "value_map", "pages_per_worker", "max_workers")


def merge_saved(existing: dict | None, new: dict) -> dict:
    """``new`` overlaid on ``existing``, keeping KEPT_FIELDS and saved auth (``auth: None`` = not sent)."""
    existing = existing or {}
    merged = {**existing, **new}
    for field in KEPT_FIELDS:
        if field in existing:
            merged[field] = existing[field]
    if merged.get("auth") is None and existing.get("auth") is not None:
        merged["auth"] = existing["auth"]
    return merged
