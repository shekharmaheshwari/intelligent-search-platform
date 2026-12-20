# Shopify Connector

Imports a Shopify store's products into an ISP index (connector type `shopify`).
User-facing reference: [Connectors → Shopify](../frontend/public/docs/connectors.html).
This document covers how it works.

## Where the code is

| File | Role |
|---|---|
| `services/infra/shopify/client.py` | Store host, HTTP client, retries (429/5xx with `Retry-After`, GraphQL `THROTTLED`), per-store Admin API cost budget (`Throttle`), request/retry `Stats` |
| `services/infra/shopify/storefront.py` | Public `/products.json`, paged 250 at a time |
| `services/infra/shopify/admin.py` | Admin GraphQL API: products 20 per page, every variant (100 per follow-up page), search query (`status:active`, or `updated_at:>'…'`) |
| `services/infra/shopify/mapping.py` | Product → ISP document (`to_document`) |
| `services/infra/shopify/connector.py` | `iter_documents(cfg, scan)` page iterator; `Scan` record; token decryption |
| `services/infra/shopify/sync.py` | Incremental-refresh watermark |
| `routers/shopify_connector.py` | `POST /connectors/shopify` (save), `POST /ingest/shopify` (import) |
| `routers/shopify_ingest.py` | Ingest (incremental, removals, reconciliation) and rebuild |
| `routers/batch_ingest.py` | Shared batch writer and replacement-collection rebuild |
| `services/infra/connector_secrets.py` | Token encryption and redaction |

## Storefront or Admin API

- **No token:** `GET https://{store}/products.json?limit=250&page=N`. Published
  products only. 401/403/404 → "add an Admin API access token".
- **Token:** Admin GraphQL API at `/admin/api/{api_version}/graphql.json`
  (`read_products`). A product's first 25 variants come with it; the rest are
  fetched so price and stock reflect every variant. `max_products` stops
  before variants are fetched for products past the limit.

## Document mapping

`id` (product id), `title`, `content` (description as plain text), `url`,
`source_type: shopify`, `handle`, `vendor`, `product_type`, `tags`, `images`,
`image`, `available` and `in_stock` (any variant for sale), `skus`, `price`
(lowest variant), `compare_at_price` (when higher), `currency` (Admin API),
`created_at` / `updated_at` / `published_at`, and one list field per option
(`size`, `color`, …; "Default Title" is dropped).

## The token

Stored encrypted (`enc:v1:…`) and never returned; the form shows "saved" with
Replace / Remove. See [Secrets Strategy → Connector secrets](secrets-strategy.md).

## Streaming

`iter_documents` yields mapped documents per Shopify page. `BatchWriter`
regroups them (≤ 500 documents, ≈ 4 MB of text) and runs extensions → static
fields → schema → chunking → embedding → upsert per batch. The status shows
`crawled` (products fetched), `indexed`, `retries` and `failed`; `total` is set
once the whole catalogue has been read.

All imports from one store in a process share its Admin API budget: after each
call `Throttle` records `extensions.cost.throttleStatus`, and before the next
call it waits until enough points have refilled.

## Incremental refresh (ingest)

```
started = now
fp      = hash(connector settings without the token, token mode, extensions, chunking)
since   = watermark − 10 min   if a saved watermark has the same fp and the index has docs
          none (full read)     otherwise

Admin API:  products(query: "updated_at:>'since'")   ← any status, so archived/draft come back
Storefront: read every product; re-index only updated_at ≥ since

write changed products (BatchWriter, append)
remove products seen but excluded (sold out with include_unavailable off; archived/draft)
reconcile deletions   only after a complete, unfiltered read (no max_products,
                      not an Admin change query) that saw at least one product
save watermark = started   only if no product failed and max_products = 0
```

- A failed run, or any failed product, leaves the previous watermark, so the
  next run re-reads everything since then.
- Reconciliation deletes `source_type:=shopify` documents (all their chunks)
  whose product id wasn't seen.
- Scheduled reindex in `refresh` mode runs this ingest; `rebuild` mode runs a
  full rebuild.

## Rebuild

`shopify_ingest.rebuild` reads the whole store into a replacement collection
(`batch_ingest.rebuild_into_replacement`). Manual documents and field settings
go in before the switch; any failed document or manual document discards the
replacement and keeps the live index. A successful rebuild saves a fresh
watermark. See [Typesense Integration → Collection versions](02-typesense-integration.md#collection-versions).

## Benchmark

`tools/bench_shopify_ingest.py` runs synthetic catalogues through the pipeline
(fake store; embedding and Typesense stubbed) and compares streaming with
collecting everything first:

| Case | Peak memory (streaming vs collect-all) |
|---|---|
| 50k small products | 6.9 MB vs 100 MB |
| 2k products, 60 KB descriptions | 35 MB vs 132 MB |
| 1k products, 150 variants each | 12 MB vs 12 MB |
| Mixed (10.8k) | 17 MB vs 47 MB |

Request counts are identical. Run it from `backend/`:
`uv run python ../tools/bench_shopify_ingest.py [--quick]`.
