<!--
  Copyright 2026 Shekhar Maheshwari & Vipin Mishra
  SPDX-License-Identifier: Apache-2.0
-->

# Site Builder

Build a storefront search page on any ISP index, with no code, and publish it at
`/p/<id>`. Open it from ISP: **sidebar → Site Builder ↗**. The index you're viewing
is pre-selected.

A published page includes hybrid/semantic/keyword search, typeahead with keyboard
navigation, facets and price bands, sort, the AI overview, photo search, quick view,
the chat assistant, browse personalisation from the shopper's action history, and
search analytics. Page creators control the look: colour schemes and custom colours,
logo, announcement bar, hero, card style, page width, font and more.

## How it fits into ISP

| Part | Where |
|---|---|
| Builder UI + published pages (Astro SSR, Node) | `sitebuilder/` — this folder, port **4321** |
| Page storage + API (`/v1/pages`, table `site_pages`) | `backend/src/isp/routers/pages.py`, `models/page.py` |
| Sidebar link | `frontend/src/components/sources/SourcesSidebar.svelte` |

- **Editing** pages (`/v1/pages…`) needs the ISP login when `AUTH_ENABLED=true`.
- **Published pages** read `GET /v1/pages/{id}/public`, which needs no login, so
  shoppers don't sign in.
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
```

## Configuration

| Variable | Used by | Default |
|---|---|---|
| `PUBLIC_ISP_API_URL` | browser (build time) | `http://localhost:8001` |
| `PUBLIC_ISP_UI_URL` | "Open ISP" link (build time) | `http://localhost:3001` |
| `ISP_API_INTERNAL_URL` | server-side render of `/p/<id>` (runtime) | falls back to `PUBLIC_ISP_API_URL` |
| `SITEBUILDER_URL` | **isp-api** — builds each page's public URL | `http://localhost:4321` |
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
