<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->

# Site Builder

Build a storefront search page on any ISP index or [search pipeline](../docs/searchPipelines.md),
with no code, and publish it at `/p/<id>`. Open it from ISP: **sidebar → Site Builder ↗**. The index you're viewing
is pre-selected.

A published page includes hybrid/semantic/keyword search, typeahead with keyboard
navigation, facets and price bands, sort, the AI overview, photo search, quick view,
the chat assistant, browse personalisation from the shopper's action history, and
search analytics. Page creators control the look: colour schemes and custom colours,
logo, announcement bar, hero, card style, page width, font and more.

## Cart page and checkout

A published page can sell. Product cards and the PDP get **Add to cart**; the
shopper's cart is kept per store in the browser (`isp-cart-id:<store>`) and
priced in the store's currency (minor units, so JPY and KWD format correctly).

- **Design the cart page**: open a page and choose **Cart page** in the page
  toggle. Layout grid, looks per screen size, custom CSS, header and footer work
  like the PDP designer. Components: title, lines, summary, checkout button,
  continue shopping, note, back link and breadcrumbs. Published at `/p/<id>/cart`.
- **Checkout**: the button appears once the page's store has a payment
  connection (`GET /v1/checkout/available`). Clicking it sends the shopper to
  Stripe; they come back to `/p/<id>/checkout/success`, which waits for the
  verified webhook before saying the order is paid.
- **Checkout settings** in the builder link to the console's **Payments** page
  (`?view=payments`) to connect a provider.

Commerce is on by default in ISP; `COMMERCE_ENABLED=false` turns it off. Published routes ask
`GET /v1/features` on the server before rendering: when it's off (or ISP doesn't
answer), the Cart page option and checkout settings are hidden in the builder,
saved Checkout buttons aren't shown, and the return pages say payment status is
temporarily unavailable without suggesting another payment.

Set up payments and read the full flow in [Checkout and Payments](../docs/checkout-payments.md).
Orders are managed in the separate [Orders app](../orders/README.md).

## Pages on a pipeline

Pick a pipeline under **Pipelines (a tab per source)** in the builder's source picker.
The published page searches every source in one call and shows a tab bar with each
tab's result count (`–` for a source that failed). Compared with a page on one index:

- **Per-tab facets and chat**: click a tab on the canvas, or use **Configure tab**
  in the properties panel, to set that tab's facets and chat.
  - **All tab**: facets are chosen from the fields every source shares. It has no
    chat, because chat answers from one index.
  - **Source tab**: facets are chosen from the fields marked as facets on that index
    in ISP. All of them are shown until you change the list. Chat can be turned on
    with its own title, placeholder and suggestions, and answers from that index.
  - On the published page, the sidebar and the chat button follow the active tab.
    Switching tabs drops filters the new tab doesn't offer, and changing source
    starts a new conversation.
- **Cards**: filled from the pipeline's card mapping for each source, so the
  card-field pickers are replaced by a hint. Chat products use the same mapping.
- **Analytics**: impressions and clicks are recorded under the index each result
  came from.
- **AI overview**: shown only on a single-source tab.
- **Turned off**: photo search and the price filter, which each work on one index.
  The builder shows a hint in their place.
- **Paging**: the All tab offers only as many pages as the pipeline serves (`max_page`).

A page stores either an `index_id` or a `pipeline_id`, never both. Deleting the
pipeline deletes its pages. Per-tab settings are stored in the page's `tabs`, keyed
by the source's index id:

```json
"tabs": {
  "847bf1f24c72": { "facets": ["category", "manufacturer"], "chat": { "enabled": true, "title": "Accessory help" } },
  "22ffabfef4d1": { "facets": null, "chat": { "enabled": false } }
}
```

`facets: null` (or no entry) means every facet of that source. The All tab uses
the page's `facets`, and can't have chat.

In code, the published page searches through a `SearchProvider`
(`src/lib/search/`): `IndexSearchProvider` or `PipelineSearchProvider`, chosen by
`providerFor(config)`. The search controller only uses that interface.

## How it fits into ISP

| Part | Where |
|---|---|
| Builder UI + published pages (Astro SSR, Node) | `sitebuilder/` — this folder, port **4321** |
| Page storage + API (`/v1/pages`, table `site_pages`) | `backend/src/isp/routers/pages.py`, `models/page.py` |
| Pipeline search (`/v1/pipelines/{ref}/search/public`) | `backend/src/isp/routers/pipelines.py` |
| Sidebar link | `frontend/src/components/sources/SourcesSidebar.svelte` |
| Carts, checkout, payments (`/v1/carts`, `/v1/checkout`, `/v1/payments/webhook`) | `backend/src/isp/routers/cart.py`, `checkout.py` |

- **Editing** pages (`/v1/pages…`) needs the ISP login when `AUTH_ENABLED=true`.
- **Published pages** read `GET /v1/pages/{id}/public` and search through the
  public index or pipeline endpoints, and use the public cart and checkout
  endpoints. None of these need a login, so shoppers don't sign in.
- **Login hand-off**: ISP keeps its JWT in localStorage, which is per-origin. The
  sidebar link therefore passes it as `#isp_token=…` (a URL fragment is never sent
  to a server). The builder stores it and removes it from the address bar. If it is
  missing or expired, the builder asks you to reopen it from ISP.

## Run

With Docker, alongside the rest of ISP:

```bash
docker compose up -d sitebuilder        # http://localhost:4321/builder
```

For local development:

```bash
cd sitebuilder
cp .env.example .env
npm install
npm run dev                             # http://localhost:4321/builder
npm test                                # vitest (tests/)
```

## Configuration

| Variable | Used by | Default |
|---|---|---|
| `PUBLIC_ISP_API_URL` | browser (build time) | `http://localhost:8001` |
| `PUBLIC_ISP_UI_URL` | "Open ISP" link (build time) | `http://localhost:3001` |
| `ISP_API_INTERNAL_URL` | server-side render of `/p/<id>` (runtime) | falls back to `PUBLIC_ISP_API_URL` |
| `SITEBUILDER_URL` | **isp-api** — builds each page's public URL and Stripe return URLs | `http://localhost:4321` |
| `PUBLIC_SITEBUILDER_URL` | **isp-ui** — sidebar link (build time) | `http://localhost:4321/builder` |

## Importing pages from the standalone builder

Pages made with the earlier standalone `isp-page-builder` can be copied into ISP.
Their ids are kept, so existing `/p/<id>` links keep working, and the script is safe
to re-run:

```bash
SOURCE_DATABASE_URL=postgresql://isp:isp@localhost:5433/isp_page_builder \
DATABASE_URL=postgresql://isp:isp-dev-password@localhost:5432/isp \
python sitebuilder/scripts/import_pages.py --dry-run   # drop --dry-run to import
```
