# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Pieces of image search shared by the per-index and pipeline endpoints:
whether an index is ready for it, and the sanitised Typesense filter.
"""
from __future__ import annotations

import re

from isp.models import IndexMeta
from isp.services.infra import image_embedding
from isp.services.infra import typesense_client as ts

_FIELD_RE = re.compile(r"^[A-Za-z0-9_.]+$")


def image_search_ready(meta: IndexMeta, model: str | None = None) -> bool:
    """True when image search is on for the index, the global image model is
    configured, and product images were indexed with that model."""
    model = image_embedding.get_image_model() if model is None else model
    cfg = meta.image_search or {}
    last_run = cfg.get("last_run") or {}
    return bool(
        cfg.get("enabled") and not (meta.is_external or meta.external_collection)
        and model and image_embedding.model_available(model)
        and last_run.get("state") == "done" and last_run.get("model") == model
    )


def image_filter(index_id: str, filters: dict[str, list[str]]) -> str | None:
    """Typesense filter_by from ``field → values``; field names and values are sanitised."""
    if not filters:
        return None
    types = {f["name"]: f["type"] for f in ts.get_all_fields(index_id)}
    parts = []
    for field, values in filters.items():
        values = [str(v) for v in (values or []) if str(v).strip()]
        if not values or not _FIELD_RE.match(field) or field not in types:
            continue
        if types[field].startswith("string"):
            vals = ",".join("`" + v.replace("`", "") + "`" for v in values)
        else:
            nums = [v for v in values if re.fullmatch(r"-?\d+(\.\d+)?|true|false", v)]
            if not nums:
                continue
            vals = ",".join(nums)
        parts.append(f"{field}:=[{vals}]")
    return " && ".join(parts) or None
