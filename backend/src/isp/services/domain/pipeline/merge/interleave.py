# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Round-robin: first hit of each source, then the second of each, and so on."""
from __future__ import annotations

from collections.abc import Sequence

from isp.services.domain.pipeline.models import SourceResult


def interleave(results: Sequence[SourceResult], limit: int) -> list[dict]:
    lists = [[{**h, "_source": r.index_id} for h in r.hits] for r in results if r.ok]
    out: list[dict] = []
    depth = 0
    while len(out) < limit and any(depth < len(lst) for lst in lists):
        for lst in lists:
            if depth < len(lst) and len(out) < limit:
                out.append(lst[depth])
        depth += 1
    return out
