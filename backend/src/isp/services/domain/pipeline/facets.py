# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Facets for the merged "All" tab: only fields every source has, with counts
summed per value. Input and output use Typesense's ``facet_counts`` shape.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from isp.services.domain.pipeline.models import SourceResult


def shared_facets(results: Sequence[SourceResult]) -> list[dict]:
    # Failed and skipped sources say nothing about their fields. A source that
    # searched but returned no facets has no shared field, so it empties the set.
    usable = [r for r in results if r.ok and not r.skipped]
    if not usable:
        return []
    by_source = [{f["field_name"]: f for f in r.facet_counts if "field_name" in f} for r in usable]
    shared = set(by_source[0]).intersection(*by_source[1:])
    out = []
    for name in sorted(shared):
        counts: Counter = Counter()
        for facets in by_source:
            for c in facets[name].get("counts", []):
                counts[str(c.get("value"))] += int(c.get("count", 0))
        out.append({
            "field_name": name,
            "counts": [{"value": v, "count": n} for v, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))],
        })
    return out
