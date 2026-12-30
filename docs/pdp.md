# Product details page (PDP) API

Each index can serve one product at a time to a storefront's product page. The index's **PDP** tab decides which fields that API returns. Fields that are off never leave the server.

## Set it up

1. Open an index and go to the **PDP** tab.
2. Turn on **Enable product page API**.
3. Tick the fields to return. You can rename each field's display label.
4. Click **Save PDP settings**. The response preview on the right shows exactly what a storefront gets.

The tab lists every field found in the 20 most recent documents. That includes fields stored inside a document's `metadata`. The first time you open the tab, common product fields (title, price, images, URL, description and a few more) are ticked. Everything else starts off.

A saved field that no recent document has is marked **not in documents**. It stays saved, and it's returned when a document has it.

## Public endpoint

```
GET /v1/indexes/{index id or slug}/products/{document id}
```

No login is needed. Requests are rate limited to 240 a minute per IP.

```json
{
  "index_id": "3f9c…",
  "product": { "id": "gp-1042", "title": "Blue ceramic planter", "price": 24.99, "brand": "Terra & Co" },
  "labels":  { "title": "Name", "price": "Price", "brand": "Brand" }
}
```

- `product` always has `id`, plus each enabled field that has a value. When a field exists both at the top level and inside `metadata`, the top-level value wins.
- `labels` holds the display labels of the enabled fields, in the order set on the tab.
- If the index doesn't exist, the PDP API is off, or there's no such document, the response is the same `404`. That way nothing reveals which indexes exist.
- Embeddings, chunk and image-index bookkeeping, and editorial fields (`popularity`, `is_featured`, boost queries) are never offered and never returned.
- External indexes only return documents that match the source's own filter.
- Document ids can contain spaces, `+`, `/` and Unicode. URL-encode them (`SKU 123` → `SKU%20123`). Ids with control characters are refused, and so are external ids containing a backtick, because Typesense filters can't escape one.

## Admin endpoints (login required)

| Method | Path | Does |
|---|---|---|
| `GET` | `/v1/indexes/{id}/pdp-config` | Saved settings, plus a row for every field the documents have, each with a type and a sample value |
| `PUT` | `/v1/indexes/{id}/pdp-config` | Save `{ "enabled": bool, "fields": [{ "name", "label", "enabled" }] }` |

The saved config is stored in the index's `pdp_config` column. Rebuilds and connector changes don't touch it.

## Code

| Part | File |
|---|---|
| Rules (field discovery, trimming, cleaning the config) | `backend/src/isp/services/domain/pdp_config.py` |
| Typesense and database access | `backend/src/isp/services/domain/pdp_service.py` |
| Routes | `backend/src/isp/routers/pdp.py` |
| Admin tab | `frontend/src/features/pdp/` |

Next: Site Builder's product page designer uses this API to choose which of these fields to show and where.
