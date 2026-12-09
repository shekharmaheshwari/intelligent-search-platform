# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Reciprocal rank fusion across sources.

Scores from different indexes (and embedding models) are not comparable, so
only each hit's rank inside its own source is used: score = 1 / (k + rank).
Ties keep source order, then rank, so the output is deterministic.
"""
from __future__ import annotations

from collections.abc import Sequence

from isp.services.domain.pipeline.models import SourceResult

K = 60


def rrf(results: Sequence[SourceResult], limit: int, *, k: int = K) -> list[dict]:
    scored: list[tuple[float, int, int, dict]] = []
    for src_pos, result in enumerate(results):
        if not result.ok:
            continue
        for rank, hit in enumerate(result.hits):
            scored.append((1.0 / (k + rank + 1), src_pos, rank, {**hit, "_source": result.index_id}))
    scored.sort(key=lambda t: (-t[0], t[1], t[2]))
    return [hit for *_, hit in scored[:max(0, limit)]]
