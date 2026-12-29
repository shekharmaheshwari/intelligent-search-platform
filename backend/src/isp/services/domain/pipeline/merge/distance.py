# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Merge image-search hits by ``vector_distance``, closest first.

Only for image search: every source is searched with the same image embedding
model, so distances compare across sources (unlike text scores). It is not a
registered strategy, because text hits carry no comparable distance.
"""
from __future__ import annotations

from collections.abc import Sequence

from isp.services.domain.pipeline.models import SourceResult


def by_distance(results: Sequence[SourceResult], limit: int) -> list[dict]:
    scored: list[tuple[float, int, int, dict]] = []
    for src_pos, result in enumerate(results):
        if not result.ok:
            continue
        for rank, hit in enumerate(result.hits):
            d = hit.get("vector_distance")
            dist = float(d) if isinstance(d, (int, float)) else float("inf")
            scored.append((dist, src_pos, rank, {**hit, "_source": result.index_id}))
    scored.sort(key=lambda t: (t[0], t[1], t[2]))
    return [hit for *_, hit in scored[:max(0, limit)]]
