# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Run one search per source in parallel, with bounded concurrency and a timeout
per source. A slow or failing source becomes a ``SourceResult`` with ``error``
set, so the other sources still answer.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence

from isp.services.domain.pipeline.models import SourceResult

log = logging.getLogger(__name__)

SearchCall = Callable[[str], Awaitable[SourceResult]]


async def fan_out(index_ids: Sequence[str], call: SearchCall, *,
                  max_concurrency: int, timeout_s: float) -> list[SourceResult]:
    """Return one result per index id, in the same order as ``index_ids``."""
    gate = asyncio.Semaphore(max(1, max_concurrency))

    async def one(index_id: str) -> SourceResult:
        async with gate:
            start = time.perf_counter()
            try:
                result = await asyncio.wait_for(call(index_id), timeout=timeout_s)
            except TimeoutError:
                result = SourceResult(index_id=index_id, error="timeout")
            except Exception as exc:  # one source must not fail the pipeline
                log.warning("Pipeline source search failed: index_id=%s", index_id, exc_info=True)
                result = SourceResult(index_id=index_id, error=type(exc).__name__)
            elapsed = (time.perf_counter() - start) * 1000
            log.debug("Pipeline source searched: index_id=%s ms=%.1f error=%s",
                      index_id, elapsed, result.error)
            return SourceResult(index_id=index_id, hits=result.hits, found=result.found,
                                facet_counts=result.facet_counts, error=result.error,
                                elapsed_ms=elapsed)

    return list(await asyncio.gather(*(one(i) for i in index_ids)))
