# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Image search on one pipeline source: nearest product images to the query's
embedding. A source whose images aren't indexed with the current image model
is skipped, so the other sources still answer.
"""
from __future__ import annotations

import asyncio

from isp.models import IndexMeta
from isp.services.domain.pipeline.models import SourceQuery, SourceResult
from isp.services.infra import typesense_client as ts
from isp.services.infra.image_search_support import image_filter, image_search_ready


async def search_images(meta: IndexMeta, index_id: str, query: SourceQuery) -> SourceResult:
    if not image_search_ready(meta):
        return SourceResult(index_id=index_id, skipped=True)

    def run() -> dict:
        return ts.search_by_image_vec(meta.id, list(query.image_vector or ()), query.page,
                                      query.per_page, filter_by=image_filter(meta.id, query.filters))

    raw = await asyncio.to_thread(run)
    return SourceResult(index_id=index_id, hits=tuple(raw.get("hits") or ()),
                        found=int(raw.get("found") or 0))
