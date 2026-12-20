# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Benchmark the Shopify import pipeline on synthetic catalogues.

Measures, per case: peak Python memory, products per second, HTTP requests to
the store, and recovery after a failure part-way through. Compares the
streaming path (``iter_documents`` → ``rebatch`` → write) with the old
collect-everything path (``fetch_and_parse`` → write), using the same writer.

The store is a local fake (httpx.MockTransport, no network). Embedding and
Typesense writes are stubbed, so the numbers are the pipeline's own cost —
fetching, mapping, batching, schema normalisation — not the embedding
provider's latency or price.

Run from backend/:

    uv run python ../tools/bench_shopify_ingest.py            # all cases
    uv run python ../tools/bench_shopify_ingest.py --quick    # smaller catalogues
"""
from __future__ import annotations

import argparse
import asyncio
import gc
import json
import time
import tracemalloc
from dataclasses import dataclass

import httpx

from isp.models import IngestStatus, ShopifyConnectorConfig
from isp.routers import batch_ingest
from isp.routers import indexes as ix
from isp.services.infra.shopify import client as shopify_client, connector as sc

TOKEN = "shpat_bench"


# ── Synthetic store ──────────────────────────────────────────────────────────

def make_node(i: int, desc_bytes: int, variants: int) -> dict:
    return {
        "id": f"gid://shopify/Product/{i}", "legacyResourceId": str(i), "status": "ACTIVE",
        "title": f"Product {i}", "handle": f"product-{i}",
        "descriptionHtml": "<p>" + ("lorem ipsum " * (desc_bytes // 12 + 1))[:desc_bytes] + "</p>",
        "vendor": "Acme", "productType": "Things", "tags": ["a", "b"],
        "createdAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-02-01T00:00:00Z", "publishedAt": None,
        "onlineStoreUrl": None, "options": [{"name": "Size", "optionValues": [{"name": "S"}, {"name": "M"}]}],
        "media": {"nodes": [{"image": {"url": f"https://cdn.test/{i}.jpg"}}]},
        "_variants": [{"price": f"{10 + v % 7}.00", "compareAtPrice": None, "sku": f"S{i}-{v}",
                       "availableForSale": v % 3 == 0} for v in range(variants)],
        "priceRangeV2": {"minVariantPrice": {"currencyCode": "USD"}},
    }


class FakeStore:
    """Admin GraphQL API over generated products; can fail once at a given products page."""

    def __init__(self, spec: list[tuple[int, int, int]], fail_at_page: int | None = None):
        # spec: (count, description bytes, variants) groups
        self.spec = spec
        self.total = sum(c for c, _, _ in spec)
        self.requests = 0
        self.fail_at_page = fail_at_page
        self.pages = 0

    def node(self, i: int) -> dict:
        start = 0
        for count, desc, variants in self.spec:
            if i < start + count:
                return make_node(i, desc, variants)
            start += count
        raise IndexError(i)

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests += 1
        payload = json.loads(request.content)
        v = payload["variables"]
        if "product(id:" in payload["query"]:
            i = int(v["id"].rsplit("/", 1)[1])
            rest = self.node(i)["_variants"][25:]
            start = int(v["after"]) - 25
            chunk = rest[start:start + 100]
            end = start + len(chunk)
            return httpx.Response(200, json={"data": {"product": {"variants": {
                "nodes": chunk, "pageInfo": {"hasNextPage": end < len(rest), "endCursor": str(end + 25)}}}}})
        self.pages += 1
        if self.fail_at_page and self.pages == self.fail_at_page:
            self.fail_at_page = None
            return httpx.Response(401)                       # not retried: the run fails here
        start = int(v["after"] or 0)
        nodes = []
        for i in range(start, min(start + v["first"], self.total)):
            n = self.node(i)
            vs = n.pop("_variants")
            n["variants"] = {"nodes": vs[:25],
                             "pageInfo": {"hasNextPage": len(vs) > 25, "endCursor": "25"}}
            nodes.append(n)
        end = start + len(nodes)
        return httpx.Response(200, json={
            "data": {"products": {"nodes": nodes, "pageInfo": {"hasNextPage": end < self.total,
                                                                "endCursor": str(end)}}},
            "extensions": {"cost": {"actualQueryCost": 50, "throttleStatus": {
                "maximumAvailable": 20000, "currentlyAvailable": 20000, "restoreRate": 1000}}}})


# ── Stubs: no embedding provider, no Typesense ───────────────────────────────

@dataclass
class Sink:
    written: int = 0

    def upsert(self, _target, docs, _plan, **_k) -> int:
        self.written += len({d.get("parent_id") or d["id"] for d in docs})
        return len({d.get("parent_id") or d["id"] for d in docs})


async def _no_embed(docs, _model):
    for d in docs:
        d["vec"] = [0.0] * 8


async def _no_status(*_a, **_k):
    return None


def install(store: FakeStore, sink: Sink) -> None:
    real = httpx.AsyncClient
    shopify_client.new_client = lambda: real(transport=httpx.MockTransport(store))

    async def no_sleep(_s):
        return None

    shopify_client.sleep = no_sleep
    shopify_client._throttles.clear()
    ix._embed_in_place = _no_embed
    ix._upsert = sink.upsert
    batch_ingest.index_service.set_status = _no_status


# ── Runs ─────────────────────────────────────────────────────────────────────

def _writer(sink: Sink) -> batch_ingest.BatchWriter:
    return batch_ingest.BatchWriter("bench", "bench", ext_records=[], static_fields=None, plan=None,
                                    model="stub", status=IngestStatus(index_id="bench"),
                                    replace_chunks=False, mark_chunked=False)


async def run_streaming(cfg: ShopifyConnectorConfig, sink: Sink) -> sc.Scan:
    scan = sc.Scan()
    await _writer(sink).write_all(sc.iter_documents(cfg, scan))
    return scan


async def run_collect_all(cfg: ShopifyConnectorConfig, sink: Sink) -> None:
    docs = await sc.fetch_and_parse(cfg)
    w = _writer(sink)
    for i in range(0, len(docs), batch_ingest.MAX_DOCS):
        await w.write(docs[i:i + batch_ingest.MAX_DOCS])


async def measure(name: str, spec, path: str) -> dict:
    store, sink = FakeStore(spec), Sink()
    install(store, sink)
    cfg = ShopifyConnectorConfig(store_url="bench", access_token=TOKEN)
    gc.collect()
    tracemalloc.start()
    t0 = time.perf_counter()
    if path == "streaming":
        await run_streaming(cfg, sink)
    else:
        await run_collect_all(cfg, sink)
    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"case": name, "path": path, "products": sink.written, "seconds": round(elapsed, 2),
            "per_sec": round(sink.written / elapsed) if elapsed else 0,
            "peak_mb": round(peak / 1e6, 1), "requests": store.requests}


async def recovery(name: str, spec) -> dict:
    """Fail at the products page halfway through, then run again: how much was written, and is the second run whole?"""
    pages = -(-sum(c for c, _, _ in spec) // 20)
    store, sink = FakeStore(spec, fail_at_page=max(pages // 2, 1)), Sink()
    install(store, sink)
    cfg = ShopifyConnectorConfig(store_url="bench", access_token=TOKEN)
    failed_with = ""
    try:
        await run_streaming(cfg, sink)
    except ValueError as exc:
        failed_with = str(exc)[:60]
    first = sink.written
    store.pages = 0
    sink2 = Sink()
    install(store, sink2)
    scan = await run_streaming(cfg, sink2)
    return {"case": name, "failed_run_wrote": first, "error": failed_with,
            "rerun_wrote": sink2.written, "rerun_complete": scan.complete and sink2.written == store.total}


CASES = {
    "50k small":          [(50_000, 300, 3)],
    "large descriptions": [(2_000, 60_000, 3)],
    "many variants":      [(1_000, 500, 150)],
    "mixed":              [(10_000, 400, 3), (500, 40_000, 5), (300, 600, 120)],
}


async def main(quick: bool) -> None:
    cases = {k: [(max(c // 10, 20), d, v) for c, d, v in s] for k, s in CASES.items()} if quick else CASES
    rows = []
    for name, spec in cases.items():
        for path in ("streaming", "collect-all"):
            rows.append(await measure(name, spec, path))
            r = rows[-1]
            print(f"{r['case']:<20} {r['path']:<12} {r['products']:>7} products  {r['seconds']:>7}s  "
                  f"{r['per_sec']:>7}/s  peak {r['peak_mb']:>7} MB  {r['requests']:>6} requests", flush=True)
    print()
    for name, spec in cases.items():
        r = await recovery(name, spec)
        print(f"{r['case']:<20} failed run wrote {r['failed_run_wrote']:>6} ({r['error']}); "
              f"re-run wrote {r['rerun_wrote']:>6}, complete={r['rerun_complete']}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    asyncio.run(main(ap.parse_args().quick))
