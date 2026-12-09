# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Parallel per-source search: order, timeouts, failures and the concurrency limit."""
import asyncio

from isp.services.domain.pipeline.fanout import fan_out
from isp.services.domain.pipeline.models import SourceResult


def test_results_keep_source_order_and_record_elapsed_time():
    async def call(i):
        await asyncio.sleep(0.02 if i == "a" else 0)   # a finishes last
        return SourceResult(index_id=i, found=1)

    out = asyncio.run(fan_out(["a", "b", "c"], call, max_concurrency=8, timeout_s=1))
    assert [r.index_id for r in out] == ["a", "b", "c"]
    assert all(r.ok and r.elapsed_ms >= 0 for r in out)


def test_slow_source_times_out_without_failing_others():
    async def call(i):
        if i == "slow":
            await asyncio.sleep(1)
        return SourceResult(index_id=i, found=3)

    out = asyncio.run(fan_out(["fast", "slow"], call, max_concurrency=8, timeout_s=0.05))
    assert (out[0].ok, out[0].found) == (True, 3)
    assert (out[1].error, out[1].found) == ("timeout", 0)


def test_failing_source_becomes_an_error_result():
    async def call(i):
        if i == "bad":
            raise ConnectionError("down")
        return SourceResult(index_id=i, found=1)

    out = asyncio.run(fan_out(["ok", "bad"], call, max_concurrency=8, timeout_s=1))
    assert out[0].ok
    assert out[1].error == "ConnectionError"


def test_concurrency_limit_is_respected():
    state = {"now": 0, "peak": 0}

    async def call(i):
        state["now"] += 1
        state["peak"] = max(state["peak"], state["now"])
        await asyncio.sleep(0.01)
        state["now"] -= 1
        return SourceResult(index_id=i)

    asyncio.run(fan_out([str(i) for i in range(10)], call, max_concurrency=3, timeout_s=1))
    assert state["peak"] == 3


def test_empty_source_list():
    async def call(i):
        raise AssertionError("not called")
    assert asyncio.run(fan_out([], call, max_concurrency=2, timeout_s=1)) == []
