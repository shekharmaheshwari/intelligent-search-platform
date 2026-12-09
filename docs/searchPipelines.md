# Search Pipelines

A **pipeline** puts several indexes (its *sources*) behind one search API. Each
source becomes a **tab**, and an optional **All** tab merges every source into
one ranked list. A storefront makes one call and gets the active tab's hits plus
a result count for every tab.

Example: a *Mobile store* pipeline over the *Phones*, *Tablets*, *Smartwatches*
and *Accessories* indexes. Each source keeps its own ranking, boosts and
personalisation. The pipeline only decides which sources to call, how to merge
them and what to show on a card.

---

## Concepts

| Term | Meaning |
|---|---|
| **Source** | An index in the pipeline, with a tab label, position, on/off switch, fixed filter and card mapping. |
| **Tab** | `all` (merged) or a source's index id. `tab: null` in a search means the pipeline's default tab. |
| **Fixed filter** | Always applied to one source, e.g. `{"brand": ["Apple"]}`. When the shopper filters the same field, only values in both survive. If none survive, that source is skipped. |
| **Card mapping** | Card role (`title`, `price`, `image`, `badge`, `url`, `subtitle`) → field path in that source's documents, e.g. `images[0].url`. Unmapped roles fall back to a field with the same name. Each hit carries the result as `_card`. |
| **Merge strategy** | How the All tab orders hits: `rrf` (reciprocal rank fusion on each hit's rank in its source, k = 60) or `interleave` (round-robin). Scores from different indexes aren't comparable, so only ranks are used. |
| **Version** | Changes on every save. It is part of the cache key, so an edit takes effect immediately. |

### Settings

| Setting | Default | Allowed |
|---|---|---|
| `show_all_tab` | `true` | |
| `default_tab` | `all` | `all` (needs `show_all_tab`) or an enabled source |
| `merge_strategy` | `rrf` | `rrf`, `interleave` |
| `source_timeout_s` | `1.5` | 0.1 – 10 |
| `max_concurrency` | `8` | 1 – 32 |
| `max_all_page` | `10` | 1 – 50 |

Other limits: at most 20 sources, names up to 80 characters, tab labels up to 40
characters and unique within the pipeline. Slugs are lowercase letters, digits
and dashes.

---

## How a search runs

```
POST /v1/pipelines/{ref}/search/public  {q, tab, page, per_page, mode, filters}
  │
  ├─ resolve tab (null → default; default falls back if its source is gone)
  ├─ All tab: refuse page > max_page (400)
  ├─ cache hit? → return   (Redis, 30 s, key = pipeline id + version + tab + query)
  │
  ├─ fan out to every enabled source (bounded concurrency, per-source timeout)
  │     each source, inside the fan-out:
  │       combine shopper filters with its fixed filter  → no overlap: skip
  │       filter on a field it lacks                      → skip
  │       All tab:      fetch top page × per_page hits
  │       active tab:   fetch the requested page
  │       other tabs:   count only (per_page = 1)
  │
  └─ shape the response
        tabs:   one per source with found / error, plus All (sum of sources)
        hits:   All → merged list sliced to the page; source tab → that source's page
        facets: All → fields every searched source has, counts summed;
                source tab → that source's facets
        each hit: {document, _source, _card}
```

A source that fails or times out sets `error` on its tab. The other tabs still
answer, so one slow index never breaks the page.

**Paging the All tab.** To merge page *n*, each source returns its top
*n × per_page* hits. That costs more on deeper pages, so the All tab serves up
to `min(max_all_page, 250 // per_page)` pages (250 is Typesense's per-page cap).
Every response includes this limit as `max_page` (`null` on source tabs), so
clients don't offer pages that would be refused.

---

## API

All `{ref}` segments accept the pipeline's id or its slug.

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/v1/pipelines` | login | List pipelines |
| POST | `/v1/pipelines` | login | Create (201) |
| GET | `/v1/pipelines/{ref}` | login | Full pipeline, including fixed filters and settings |
| PUT | `/v1/pipelines/{ref}` | login | Replace |
| DELETE | `/v1/pipelines/{ref}` | login | Delete (204). Also deletes Site Builder pages built on it |
| GET | `/v1/pipelines/{ref}/public` | open | Tabs, each source tab's `card_mapping`, and the default tab for a storefront (no filters or limits) |
| POST | `/v1/pipelines/{ref}/search/public` | open | Search |

Errors: `404` unknown pipeline; `409` slug taken; `422 {"errors": [...]}` failed
validation (e.g. a fixed filter on a field the source can't filter on); `400`
unknown tab, or a page past the All tab's limit.

```bash
curl -X POST http://localhost:8001/v1/pipelines/mobile-store/search/public \
  -H "Content-Type: application/json" \
  -d '{"q": "charger", "tab": null, "page": 1, "per_page": 12, "mode": "hybrid", "filters": {}}'
```

```jsonc
{
  "active_tab": "all",
  "tabs": [
    {"key": "all",          "label": "All",         "found": 661, "error": null},
    {"key": "22ffabfef4d1", "label": "Phones",      "found": 51,  "error": null},
    {"key": "847bf1f24c72", "label": "Accessories", "found": 580, "error": "timeout"}
  ],
  "hits": [{"document": {...}, "_source": "22ffabfef4d1", "_card": {"title": "...", "price": 799}}],
  "found": 661,
  "page": 1,
  "max_page": 10,
  "facet_counts": [{"field_name": "brand", "counts": [{"value": "Apple", "count": 40}]}]
}
```

Request limits: `per_page` 1 – 50, `page` ≥ 1, `mode` `hybrid` | `lexical` |
`semantic`. A browse with no query should send `q: "*"` and `mode: "lexical"`.

---

## Admin UI

**Sidebar → Pipelines → +** creates a pipeline. The editor has these tabs:

- **Sources**: name and slug, then add indexes, reorder them, switch them on or
  off, and remove them.
- **One tab per source**: its label, fixed filter and card mapping.
- **Search test**: run a query and see the tabs, counts and merged results as a
  storefront would.
- **API**: the search and tabs URLs to copy, with the request and response shape.

Code: `frontend/src/features/pipelines/` follows a repository → store →
components pattern. The store drops a save's result if the user has since
switched to another pipeline.

---

## Site Builder pages

In the Site Builder, the index picker also lists **Pipelines (a tab per source)**.
A page built on a pipeline:

- shows a tab bar with each tab's count. A source that failed shows `–`.
- sets facets and chat **per tab**. In the builder, click a tab on the canvas (or
  use **Configure tab**):
  - The All tab's facets are chosen from the fields every source shares. It has
    no chat, because chat answers from one index.
  - A source tab's facets are chosen from the fields marked as facets on that
    index. All of them are shown until changed. Its chat answers from that index.
  - Settings are stored in the page's `tabs`, keyed by index id. The published
    page's sidebar and chat button follow the active tab. Switching tabs drops
    filters the new tab doesn't offer.
- fills cards from each hit's `_card`, so the card-field pickers are replaced by
  a hint pointing to the pipeline's card mapping. Chat products get the same
  mapping from the tab's `card_mapping` in `GET /public`.
- records impressions and clicks under the index each result came from.
- runs the AI overview only on a single-source tab.
- turns off photo search and the price filter, which each work on one index.

A page stores either `index_id` or `pipeline_id`. The database enforces exactly
one, and deleting a pipeline deletes its pages.

Code: `sitebuilder/src/lib/search/` holds a `SearchProvider` interface with
`IndexSearchProvider` and `PipelineSearchProvider`. The search controller only
uses the interface.

---

## Code layout

```
backend/src/isp/
  services/domain/pipeline/     ← no I/O; ports are Protocols
    models.py  validation.py  errors.py
    service.py                  ← create/update/delete/list, search
    fanout.py                   ← bounded, timed concurrent calls
    filters.py  mapping.py  facets.py
    merge/  rrf.py  interleave.py  registry.py
    ports.py                    ← PipelineRepository, SourceSearcher, ResultCache, MergeStrategy
  services/infra/pipeline/      ← adapters
    schema.py                   ← DDL (run by init_db)
    pg_repository.py  index_searcher.py  redis_cache.py
    wiring.py                   ← composition root (get_pipeline_service)
  models/pipeline.py            ← API schemas
  routers/pipelines.py          ← /v1/pipelines
```

Add a merge strategy by writing a function `(results, limit) -> list[hit]` in
`merge/` and adding it to `_STRATEGIES` in `merge/registry.py` (or calling
`register`). Validation accepts any registered name.

### Tables

`search_pipelines` (id, slug, name, description, settings JSONB, version) and
`search_pipeline_sources` (pipeline_id, index_id, label, position, enabled,
fixed_filter JSONB, card_mapping JSONB). Deleting an index removes it from every
pipeline. They are named `search_*` because some dev databases still hold
unrelated `pipelines` tables from an earlier experiment. See
[Database](03-database.md#tables-search_pipelines-and-search_pipeline_sources).

---

## Testing

```bash
cd backend && PYTHONPATH=src uv run --with pytest --with pytest-asyncio \
  python -m pytest tests/services/domain/pipeline tests/services/infra/pipeline \
  tests/routers/test_pipelines_api.py tests/routers/test_pages_pipeline.py -q

cd frontend && npx vitest run tests/features/pipelines
cd sitebuilder && npm test
```

Domain tests use in-memory fakes. Postgres tests run inside a transaction that is
rolled back, and are skipped when the database is unreachable.
