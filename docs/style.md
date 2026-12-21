# Site Builder — Styling, Layout and Themes

Status: **plan** (not implemented yet)

Goal: **supported composable layouts with extensible styling.** A page is
built from a fixed set of section types placed into defined layout regions,
styled through documented variables and classes, and extended with
validated custom CSS. A whole look can be saved as a theme and reused.
Layouts outside the region model below are not a goal.

---

## 1. Three layers

| Layer | Controls | Owned by |
|---|---|---|
| **Design settings** | colours, fonts, spacing, radius, shadows | theme → CSS variables |
| **Layout** | regions, which sections sit in them, order, variant, presentation | theme (`style` part of each section) |
| **Custom CSS** | anything the first two can't express | theme, site, page |

Separately, each section has **content** (text, images, links, items),
which belongs to the page and is never replaced by applying a theme (§2.3).

```
theme package ──► design settings ──► CSS variables ─┐
              ├─► layout + section styles ──► components ─┼─► published page
              └─► custom CSS ──► backend pipeline ──► scoped CSS ┘
page ─────────────► section content ──────────────────┘
```

Override order is defined by cascade layers (§4.5), not by load order.

---

## 2. Layout model

### 2.1 Regions

A page has a fixed set of regions. Each section is placed in exactly one.

```
┌──────────────────────── top ────────────────────────┐  announcement, header
├──────────────────────── lead ───────────────────────┤  hero, banners, info strip
├──────── aside ───────┬──────────── main ────────────┤  filters │ results, content
│  (left | right |     │                              │
│   hidden)            │                              │
├──────────────────────── tail ───────────────────────┤  rails, image-text, newsletter
└──────────────────────── bottom ─────────────────────┘  footer
```

| Region | Arrangement | Notes |
|---|---|---|
| `top` | vertical stack, full width | sticky header option |
| `lead` | vertical stack, content width or full-bleed per section | |
| `aside` | vertical stack beside `main` | `layout.aside`: `left` / `right` / `hidden`. Below the tablet breakpoint it becomes a drawer opened from `main` |
| `main` | vertical stack | the results section lives here |
| `tail` | vertical stack | |
| `bottom` | vertical stack, full width | |

When `aside` is empty or `hidden`, `main` takes the full width. The
"filters as a top bar" look is the `filters` section with variant
`top-bar` placed in `main` above `results`; "filters in a sidebar" is the
same section with variant `sidebar` placed in `aside`.

One container type, `columns`, may appear in `lead`, `main` or `tail`. It
holds 2–4 columns, each a stack of sections. Columns cannot nest
(depth 1), and `results`/`filters` can't go inside one. That covers
side-by-side content blocks without a general grid editor.

### 2.2 Section types and rules

| Type | Allowed regions | Per page | Kinds |
|---|---|---|---|
| `announcement` | top | 0–1 | all |
| `header` | top | 0–1 | all |
| `hero` | lead | 0–1 | all |
| `banner`, `info-strip`, `feature-cards`, `link-cards`, `image-text`, `event-list`, `content`, `spacer` | lead, main, tail, columns | any | all |
| `product-rail` | lead, main, tail | 0–4 | all |
| `newsletter` | tail, bottom | 0–1 | all |
| `filters` | aside, main | 0–1, only with `results` | search |
| `results` | main | **exactly 1** | search |
| `results` | — | 0 | content |
| `footer` | bottom | 0–1 | all |
| `columns` | lead, main, tail | any | all |

The rules live in the section registry and are enforced in two places:
the builder (can't add a second header) and the backend (rejects a saved
or imported config that breaks them).

**Rules apply to the composed page**, not the page config alone: for a
page in a site, validation runs on site-shared sections + page sections
together. A page can't add a `header` when the site shares one (it can
only hide the shared one). Saving a site re-validates every page in it,
and a site change that would break a page is rejected with the page
named.

### 2.3 Section schema: role, content, style

```ts
interface Section {
  id:      string;          // unique within the page; data-section="<id>"
  role:    string;          // stable slot name, unique within the page
  type:    SectionType;     // from the registry
  region:  Region;
  visible: boolean;
  content: Record<string, unknown>;  // page-owned: text, images, links, items, query
  style:   {                          // theme-owned
    variant:  string;
    settings: Record<string, unknown>; // presentation only: columns, alignment, image ratio, size…
  };
  /** `columns` only: one stack of sections per column (2–4). Not allowed on other types. */
  children?: Section[][];
}

interface PageLayout {
  aside: 'left' | 'right' | 'hidden';
  sections: Section[];       // order within each region = array order
}
```

Each section type declares in its schema which fields are `content` and
which are `style.settings`, so the split is not a convention.

`children` is part of the schema from PR 1 (validated, stored, migrated)
even though the `columns` renderer arrives in PR 7; until then the builder
can't add one and the renderer shows the children stacked.

**Roles.** Fixed roles for singletons: `announcement`, `header`, `hero`,
`filters`, `results`, `newsletter`, `footer`. Repeatable sections get
named roles chosen by the theme or the user: `promo-1`, `promo-2`,
`visit`, `club`, `new-arrivals`, … Roles are what themes match on.

### 2.4 Applying a theme to a page

For each section in the theme:

1. **Page has a section with the same role** → take the theme's `type`
   (if compatible with the page's content — same type, or a type that
   declares it accepts that content shape), `region`, `style`; keep the
   page's `content`.
2. **No match** → add the section with the theme's sample content marked
   as placeholder; placeholders are not rendered on the published page
   until edited.

Then, for each page section whose role the theme doesn't have:

3. **It has content** → keep it, unchanged, in its current region if the
   theme allows that region, otherwise at the end of `tail`; mark it
   `visible: false` and list it under **"Kept from previous layout"** in
   the builder. Nothing the user wrote is deleted by a theme.
4. **It has no content** → removed — **except structural roles**:
   `results` (and `filters` if the page has facets configured) are never
   removed from a search page, even though they hold no content. If the
   theme's search layout lacks them, they stay in `main` with default
   style.

**Page kinds.** A theme package carries a layout per page kind
(`layouts.search`, `layouts.content`); both optional. Applying uses the
layout for the page's kind. If the theme has no layout for that kind,
only design settings and CSS are applied and the page layout is left
as it is. A `search` layout must contain exactly one `results`; a
`content` layout must contain none — packages that break this are
rejected on import, so a search page can never receive a layout without
results or a content page one with results.

The result is validated as a composed page (§2.2) before it is saved;
if it fails, nothing changes.

The builder shows a preview and a summary ("2 sections restyled,
1 added, 1 hidden") before applying, and applying is undoable
(`actionHistoryService`).

---

## 3. Design settings → CSS variables

Current theme settings stay (`themeHelper.ts` → `themeStyle()`). Additions:

- `font_heading`, `font_body` (replaces `font`; the old value fills both)
- more fonts: Oswald, Work Sans, Anonymous Pro, Inter Tight, Space Grotesk, …
- `eyebrow_case` (`upper` / `none`), `eyebrow_tracking`
- `chip_style`, `filter_bar_bg`
- stock colours: `in_stock`, `low_stock`, `sold_out`
- grid up to 5 desktop columns; card variant `image-only`
- badge position (`top-left`, `top-right`, `bottom-left`)

### Public styling API

A documented contract; renaming one is a breaking change (major
theme-format version).

**Variables** (set on `.isp-page`):

```
--accent --on-accent --bg --surface --text --text-muted --border
--font-heading --font-body --radius-card --btn-radius --gap --section-pad
--nav-bg --nav-fg --hero-bg --hero-fg --footer-bg --footer-fg
--badge-bg --badge-fg --price-color --in-stock --low-stock --sold-out
```

**Classes** (BEM, prefixed `isp-`):

```
.isp-page  .isp-region--top|lead|aside|main|tail|bottom
.isp-announcement  .isp-announcement__item
.isp-header        .isp-header__logo  .isp-header__links  .isp-header__icons
.isp-hero          .isp-hero__eyebrow .isp-hero__title    .isp-hero__chips  .isp-hero__media
.isp-filters       .isp-filters__item .isp-filters__count .isp-filters__sort
.isp-results       .isp-card  .isp-card__media  .isp-card__badge  .isp-card__title  .isp-card__price
.isp-pagination
.isp-footer
```

Each section root also has `data-section="<id>"`, `data-role="<role>"`
and `data-variant="<variant>"`.

The list is published in `frontend/public/docs/` as the "Site Builder
styling reference".

---

## 4. Custom CSS

### 4.1 Trust model

**The backend is the only place CSS is validated, scoped and compiled.**
Clients send source; they never send CSS that is served as-is.

```ts
interface CustomStyle {
  lang:     'css' | 'scss';
  source:   string;     // as typed; stored for editing
  // set by the backend only — ignored if a client sends it
  compiled: string;     // validated, scoped CSS served on the page
  hash:     string;
}
```

Every path that stores CSS goes through the same backend function,
`custom_css.prepare(source, lang, scope_id)`:

- page create / update (`routers/pages.py`)
- site create / update (§6)
- theme library create / update (`routers/site_themes.py`)
- theme import (a package is re-prepared on import, never trusted)
- applying a theme (re-prepared for the target page's scope id)

Preview uses the same function: the builder calls
`POST /v1/site-css/preview` (dry run, nothing stored) and shows exactly
what will be published. There is no second implementation in the Site
Builder.

### 4.2 Pipeline (backend, `services/infra/custom_css.py`)

1. **Limits on input** — source ≤ 50 KB; reject before parsing.
2. **Compile** (SCSS only, §4.4).
3. **Parse** with `tinycss2`. Parse errors → 422 with line/column.
4. **Validate and rewrite** (allow-list, not block-list):
   - at-rules allowed: `@media`, `@supports`, `@container`, `@keyframes`,
     `@font-face` (uploaded fonts only), `@layer` (rewritten, §4.5).
     Everything else (`@import`, `@charset`, `@namespace`, `@page`,
     `@property`, `@counter-style`, `@font-feature-values`, …) → rejected.
   - `url()`: see §4.3.
   - rejected anywhere: `</style`, `<!--`, `-->`, `<`, `expression(`,
     `javascript:`, `behavior:`, `-moz-binding`, backslash escapes that
     decode to any of these.
5. **Scope and namespace** (§4.5).
6. **Limits on output** — compiled ≤ 100 KB, ≤ 2,000 rules, selector
   nesting depth ≤ 10.
7. **Serialise** with `tinycss2` (never string concatenation) and store.

### 4.3 URL policy

One policy for CSS, stated once:

- **In custom CSS, `url()` may only reference ISP-hosted uploads**
  (`/v1/assets/<id>` on the configured ISP origin) **or `data:` images**
  (png, jpeg, webp, gif; ≤ 200 KB each). External `https:` URLs are
  rejected — they could track visitors or change after review.
- **Section content images** (hero image, card images, logos) keep today's
  policy: `https:` URL or uploaded image, via `safeImage()`. That is
  content, not CSS, and is rendered through `<img>` with
  `referrerpolicy="no-referrer"`.

Tests cover both, and each rejects what the other allows where relevant
(e.g. an `https:` image in `url()` is rejected; the same URL as a hero
image is accepted).

### 4.4 SCSS

Shipped **after** plain CSS (separate PR). Compiled on the backend with
the Dart Sass standalone binary, bounded:

- input ≤ 50 KB (before compile)
- run as a subprocess with no load paths, source on stdin, `--no-source-map`,
  `--style=expanded`; `@use`, `@forward` and `@import` of anything other
  than `sass:` built-in modules are rejected before compile
- wall-clock timeout 2 s, CPU limit 2 s and memory limit 256 MB
  (`resource.setrlimit` in the child), output ≤ 500 KB before the CSS
  pipeline's own limits
- runs in a temp working directory with no files; the binary is pinned
  and checksum-verified in the Docker image
- a compile semaphore (e.g. 2 concurrent) so a burst of saves can't
  exhaust the API

Compiler errors return line/column; nothing is stored on error.

### 4.5 Precedence and isolation

**Cascade layers** make the override order independent of selector
specificity and load order:

```css
@layer isp-base, isp-sections, isp-theme, isp-site, isp-page;
```

One hierarchy everywhere: **built-in → theme → site → page**.

| Layer | Contents |
|---|---|
| `isp-base` | reset, typography defaults |
| `isp-sections` | all built-in component styles (Svelte `<style>` blocks wrapped in `@layer isp-sections { … }`) |
| `isp-theme` | variables from design settings, variant styles, the applied theme package's CSS |
| `isp-site` | the site's custom CSS (pages in a site only) |
| `isp-page` | the page's own custom CSS |

Contract: **each layer overrides every layer before it for the same
property, regardless of specificity** — a later layer wins for normal
declarations. So page CSS beats site CSS, which beats the theme, which
beats built-in styles. Rules that follow from it:

- built-in styles never use `!important` (lint check in CI), because
  `!important` reverses layer order;
- inline `style=""` is used only for CSS variables, never for properties
  custom CSS might want to change;
- user `@layer` blocks are rewritten as sub-layers of the layer that CSS
  belongs to (`isp-theme`, `isp-site` or `isp-page`).

Layer names use hyphens: Svelte 4's CSS parser rejects dotted names such as
`isp.sections`. The PR 2 spike confirmed Svelte keeps component scoping and
keyframe renaming inside `@layer` blocks; a Svelte preprocessor
(`src/lib/styles/cssLayers.mjs`) wraps every published component's `<style>`.
Design-setting variables are emitted as `@layer isp-theme { .isp-page { … } }`
rather than an inline `style=""`, so custom CSS can override them too.

**Scoping**: a document only ever holds one page, so all custom CSS is
scoped to `.isp-page`. What separates theme, site and page CSS is the layer
they are emitted in, and the owner prefix on global names (below).

| CSS owner | Layer | Compiled |
|---|---|---|
| page | `isp-page` | when the page is saved |
| site | `isp-site` | once when the site is saved; every page in the site uses the same compiled copy |
| theme package | `isp-theme` | on apply |

`:root`, `html`, `body` map to `.isp-page`; `body.dark .x` becomes
`.isp-page.dark .x`.

**Invalidation**: each compiled stylesheet has a content `hash`. A
published page is cached by (page version, site version, theme hash, site
CSS hash, page CSS hash). Saving a site recompiles its CSS once and bumps
the site version, so every page's cache key changes and pages pick up the
new CSS on the next request; nothing is recompiled per page.

**Global names** are namespaced as well, since selector prefixes don't
isolate them:

| Identifier | Rewrite |
|---|---|
| `@keyframes x` / `animation(-name): x` | `isp-<owner>-x` (owner = `theme`, `site` or `page`) |
| `@font-face { font-family: X }` / uses of `X` | `isp-<owner>-X` |
| `container-name` / `@container x` | `isp-<owner>-x` |
| custom properties | allowed; they inherit from the scoped root, so they stay inside the page |
| `view-transition-name`, `anchor-name` | rejected (global by design) |

**Builder isolation**: compiled CSS only matches inside `.isp-page`, which
only the canvas has, so it can't restyle the builder UI; the editor previews
through `POST /v1/site-css/preview` (the same pipeline as save). An iframe is
still the plan for full-page previews of sites (PR 6).

---

## 5. Theme packages

```json
{
  "format": 1,
  "name": "Garden",
  "description": "Cream and forest green, condensed headings, split hero",
  "theme":  { "background": "#fffdf8", "accent": "#173d2a", "font_heading": "oswald" },
  "layouts": {
    "search": {
      "aside": "hidden",
      "sections": [
        { "role": "announcement", "type": "announcement", "region": "top",  "style": { "variant": "rotating", "settings": { "interval": 5 } }, "content": { "messages": ["Free local pickup"] } },
        { "role": "header",  "type": "header",  "region": "top",  "style": { "variant": "logo-left", "settings": { "search": "icon" } } },
        { "role": "hero",    "type": "hero",    "region": "lead", "style": { "variant": "media-right", "settings": { "title_size": "display", "count_chip": true } } },
        { "role": "filters", "type": "filters", "region": "main", "style": { "variant": "top-bar" } },
        { "role": "results", "type": "results", "region": "main", "style": { "variant": "grid", "settings": { "columns": { "desktop": 5 }, "card": "image-only" } } },
        { "role": "footer",  "type": "footer",  "region": "bottom", "style": { "variant": "columns" } }
      ]
    },
    "content": { "aside": "hidden", "sections": [ "…" ] }
  },
  "custom_css": { "lang": "css", "source": "…" }
}
```

- Content in a package is **sample content** (placeholder, §2.4), never
  copied over a page's own content.
- **Export / import** as `.json`; import validates the schema, section
  rules (§2.2) and re-prepares the CSS (§4.1).
- **Library**: `site_themes` table (`id, name, package jsonb, created_at,
  updated_at`), `GET/POST/PUT/DELETE /v1/site-themes`.
- **Built-in presets** in `sitebuilder/src/themes/` (Default, Minimal,
  Bold, Garden, Midnight); CI runs them through the same validation.
- `format` is checked on import; older formats are migrated, newer ones
  are rejected with a clear message.

Themes carry look and layout only — never a store's logo, photos or copy.

---

## 6. Sites and home pages

Today every page is a search page tied to one index or pipeline. A store
home page is mostly content, with products pulled in from ISP. The
example home page (groundedgardens.us) has, in order:

announcement → header → hero with two buttons and an address line → store
info strip (hours, directions) → three feature cards (image, text, button)
→ events list → four "pathway" cards → product rail ("New plants" + "Shop
all") → image-with-text (visit us) → image-with-text (club) →
image-with-text (live sales) → newsletter signup → footer with three link
columns → legal links.

All of these fit the region model (§2): `top`, `lead`, `tail`, `bottom`,
no `aside`/`results`. The gaps are a **site** that groups pages and a few
new section types.

### 6.1 Site

```ts
type Source = { index_id: string } | { pipeline_id: string };

interface Site {
  id:         string;
  name:       string;
  slug:       string;               // /s/<slug>/…
  theme:      ThemeConfig;          // shared design settings
  custom_css: CustomStyle;          // isp-site layer (§4.5)
  shared:     Section[];            // header, footer, announcement — roles shared by every page
  home_page_id:   string;           // page served at the site root
  /** Where the header search box sends `?q=`; must be a `search` page in this site. Null = no site search. */
  search_page_id: string | null;
  /** Default source for ISP-powered sections that don't name one. Null on content-only sites. */
  default_source: Source | null;
}
```

- Page kinds: `search` (today's page: index or pipeline, exactly one
  `results`) and `content` (no `results`, no index required).
- A page may belong to a site (`site_id`); stand-alone pages keep working
  at `/p/<id-or-slug>`.
- Routes: `/s/<site>` → home page, `/s/<site>/<page-slug>` → any page.
  A custom domain can later map to a site.
- Shared sections (header, footer, announcement) are stored once on the
  site; a page can hide them but not edit them.
- Header links pick a site page or an external URL.
- **Search destination**: the header search box submits `?q=` to
  `search_page_id`. With no search page, the header search control is not
  rendered (validation rejects a header configured to show search on a
  site without one).
- **Data sources**: a search page has its own index or pipeline (as
  today). ISP-powered sections (`product-rail`, indexed `event-list`)
  declare `source` in their content, or inherit `default_source`. A
  section with neither is invalid.
- **Content-only sites** — no search page, no default source, no
  ISP-powered sections — are valid and need no index.
- Applying a theme to a site applies it to every page (§2.4 per page).

Storage: `sites` table (`id, slug, name, config jsonb, created_at,
updated_at`); nullable `site_id` and `kind` on `site_pages`.
API: `/v1/sites` CRUD and `/v1/sites/{id}/public`.

### 6.2 Section types for content pages

| Type | Variants | Content | Style settings | Data |
|---|---|---|---|---|
| `hero` (extended) | + `media-right`, `media-left` | eyebrow, title, subtitle, buttons[], meta line, image | title size, alignment | static |
| `info-strip` | `inline`, `cards` | items[] (icon, label, value, link) | — | static |
| `feature-cards` | `grid-2`, `grid-3`, `carousel` | cards[] (image, eyebrow, title, text, button) | image ratio | static |
| `event-list` | `numbered`, `cards` | title, items[] or index mapping, view-all link | — | static or ISP index |
| `link-cards` | `grid-2`, `grid-4` | cards[] (image, title, text, link) | image ratio | static |
| `product-rail` | `row`, `carousel`, `grid` | title, query / filters / sort, count, "shop all" link | card variant | **ISP search** |
| `image-text` | `image-left`, `image-right`, `full-bleed` | image, eyebrow, title, text, buttons[] | image ratio | static |
| `newsletter` | `inline`, `card` | title, text, form action URL | — | external |
| `footer` (extended) | `columns` | columns[] (title, links / address / contact), social, legal links | — | static |

- **product-rail** runs a search against its `source` (or the site's
  `default_source`) server-side at render time; cards reuse the results
  card so styling stays consistent. Empty results hide the section.
  "Shop all" links to `search_page_id` with the same query and filters,
  and is hidden when the site has no search page or the rail's source
  differs from that page's source.

  Bounds:
  - per-rail request timeout 1.5 s; at most 4 rails per page, run
    concurrently; total rail budget 2.5 s per page render — rails not
    finished by then are skipped;
  - `count` ≤ 24; only the card fields are requested;
  - cache key: (source, query, filters, sort, count, card fields), TTL
    60 s with stale-while-revalidate; requests carry **no session or
    customer context**, so results are non-personalised and safe to share
    across visitors;
  - a failed or timed-out search hides that rail (logged with the page
    and section id); the rest of the page renders normally.
- **event-list** is static, or reads an ISP index of events mapped like
  card fields.
- **newsletter**: ISP stores no emails; the form posts to the provider URL
  the user gives (`https:` only).
- Images follow the content image policy (§4.3). Rich text is markdown
  with an allow-list, never raw HTML.

### 6.3 Builder

- Site view: pages (home, search, content), site settings (theme, shared
  sections, CSS).
- Page view: regions with their sections — add from a palette (only types
  allowed in that region and not over their per-page limit), drag to
  reorder, hide, edit content and style in separate tabs.
- Page templates: "Home", "About / Visit", "Landing".

---

## 7. Where things change

| Area | Change |
|---|---|
| `sitebuilder/src/sections/*` | new — registry (types, regions, rules, content/style schema), components, editors |
| `sitebuilder/src/themes/*` | new — presets, apply (§2.4), export/import |
| `sitebuilder/src/components/builder/` | new editors: Regions/Sections, Custom CSS, Themes |
| `lib/types.ts` | `Section`, `PageLayout`, `CustomStyle`, theme additions |
| `lib/helpers/themeHelper.ts` | new variables |
| `SearchPage.svelte` | renders regions and sections through the registry |
| component `<style>` blocks | wrapped in `@layer isp-sections` |
| `pages/p/[id].astro` | layer order + custom `<style>` |
| `backend/services/infra/custom_css.py` | new — the trusted pipeline (§4) |
| `backend/services/infra/page_layout.py` | new — section rules validation (§2.2) |
| `backend/routers/pages.py` | uses both; ignores client `compiled` |
| `backend/routers/site_css.py` | new — preview endpoint |
| `backend/routers/site_themes.py` | new — theme library |
| `backend/routers/sites.py` | new — sites; `site_pages` gets `site_id`, `kind` |
| `sitebuilder/src/pages/s/[site]/[...page].astro` | new — site routes |
| `backend/Dockerfile` | pinned Dart Sass binary (SCSS PR) |
| `frontend/public/docs/` | styling reference page |

---

## 8. Tests

**Migration (PR 1)** — before any change, capture baselines from `main`:

- Visual comparisons (Playwright screenshots) at 1440, 768 and 375 px
  widths for a set of fixture pages: single index, pipeline with tabs,
  each hero style, sidebar with facets, chat open, quick view open, dark
  scheme. Pixel diff threshold ≈ 0.1%; any diff fails the PR.
- Functional checks on the migrated pages: facet filtering, price filter,
  sort, pagination, URL sync (`?q=`, filters, page), suggestions, chat
  send/receive, pipeline tab switching, quick view, image search button.
- Fixtures use mocked ISP responses (request interception) so results are
  deterministic.

**Layout**

- Every section renders in every variant with defaults, in each allowed
  region.
- Section rules: second header, `results` on a content page, `filters`
  without `results`, nested `columns`, `children` on a non-`columns`
  section — rejected by both builder and backend.
- Composed validation: a page header plus a site-shared header is
  rejected; a site change that breaks one of its pages is rejected and
  names the page.
- `aside` left/right/hidden, and drawer below the tablet breakpoint.

**Themes**

- Apply keeps all page content; matching by role; incompatible type keeps
  content; unmatched sections with content are kept and hidden;
  placeholders don't render when published; undo restores the page.
- `results` survives applying a theme to a search page, including a theme
  whose search layout omits it; a theme with no layout for the page kind
  changes only settings and CSS; packages with `results` in a content
  layout (or none in a search layout) are rejected.
- Export → import → apply is lossless; import with bad schema, broken
  rules or unsafe CSS is rejected.

**Custom CSS**

- Direct API calls with unsafe CSS are rejected or rewritten (the client
  is never trusted); client-sent `compiled` is ignored.
- Allow-list: each rejected at-rule; `</style`, escapes, `javascript:`.
- URL policy (§4.3): `https:` in `url()` rejected; ISP asset and small
  `data:` images accepted; `https:` hero image accepted.
- Scoping and namespacing: keyframes, font-face, container names
  rewritten; `:root`/`body` mapped; rules don't match outside the page.
- Precedence: page CSS beats site CSS beats theme CSS beats built-in, for
  the same property, at any selector specificity.
- Site CSS is compiled once per site save; changing it changes every
  page's cache key; page CSS edits don't recompile the site's.
- **Override contract**: for each documented class, a custom rule with a
  single class selector overrides the built-in style (rendered and
  checked with `getComputedStyle`).
- Lint: no `!important` in built-in styles.
- Limits: input size, output size, rule count.
- SCSS (its PR): compile errors with line numbers; `@use` of a file
  rejected; a pathological loop hits the time limit; memory limit; the
  semaphore caps concurrency.

**Sites**

- Routes resolve home and sub-pages; shared sections and theme apply to
  every page; stand-alone `/p/` pages are unaffected.
- Search destination: header search posts to `search_page_id`; hidden on
  a site without one; content-only site renders with no index.
- product-rail: source / `default_source` resolution; missing source
  rejected; empty results hide it; "Shop all" carries the same query and
  is hidden without a matching search page; a timed-out or failing rail
  is hidden and the page still renders within budget; cache keys differ
  by source, query, filters, sort and count; no session context sent.

---

## 9. Delivery

| PR | Scope |
|---|---|
| 1 | **First**: Svelte `@layer` spike and baseline screenshots from `main`. Then the **layout schema**: regions, section registry with content/style split, roles, `columns.children`, composed-page rules (builder + backend), migration of existing pages; visual + functional tests against the baseline. No visible change |
| 2 | Public styling API: class names, `data-*` attributes, CSS variables, cascade layers (approach chosen by the spike), override-contract tests, reference doc |
| 3 | **Trusted CSS pipeline** on the backend (validate, URL policy, scope, namespace, limits, preview endpoint), then the CSS/SCSS editor in the builder (live preview on the canvas) |
| 3b | SCSS: bounded Dart Sass compile on the backend |
| 4 | New sections and variants: rotating announcement, header links, split hero with chips, top filter bar, image-only cards, 5 columns, heading/body fonts |
| 5 | Theme packages: apply rules (§2.4), export/import, library API, built-in presets incl. Garden |
| 6a | Site and content-page data model: `sites` table and API, page `kind` and `site_id`, `search_page_id`, `default_source`, composed validation, site CSS compile and cache keys |
| 6b | Shared-section editing in the builder, site routes (`/s/…`), header search destination |
| 7 | Content sections: info strip, feature cards, link cards, image-text, events, newsletter, footer columns, `columns` container |
| 8 | product-rail (ISP-powered), page templates, "Home" starter |

PR 1 fixes the section/content schema that every later PR builds on, and
starts with the Svelte spike and baseline screenshots so the styling
approach is confirmed before it is built. The trusted CSS pipeline lands at
the start of PR 3, before any editor can save CSS.

## 10. As built

Where the implementation settled details this plan left open, or differs
from it:

- **Builder preview.** The builder canvas shows block previews, not the
  published page. *Preview* opens the real page in an iframe at `/preview`.
  The draft config arrives by `postMessage`, checked for same origin. Sample
  (placeholder) sections show only there.
- **Variant placement.** `rules.json` can limit a variant to some regions
  (`variant_regions`): sidebar filters go in `aside`; top-bar and drawer
  filters go in `main`. Both validators enforce it.
- **CSS owners.** A page carries `custom_css` (page), `theme_css` (from an
  applied theme package) and, composed in a site, `site_css`. Each one is
  compiled by the backend with its owner's prefix (`isp-page-`,
  `isp-theme-`, `isp-site-`) and served in its own `<style data-isp-css>`
  in its own layer. A site's own theme CSS replaces the page's.
- **Site responses.** `/v1/sites/{site}/…/public` returns the site, the
  page, `search_path`, `search_source` and a `cache_key`. The `/s/` route
  sends `ETag: W/"<cache_key>[-<rails>]"` and answers `If-None-Match`
  with 304.
- **Markdown.** A safe subset: paragraphs, `##`/`###`, lists, bold,
  italic, code and links. Everything is escaped first, and links go
  through the same URL policy as section links. `markdown` content has
  its own length limit (`limits.markdown`, 20 000 characters).
- **Product rails.**
  - Rails are searched in the Astro route (`lib/rails/loadRails.ts`) and
    passed to the page, so they are in the server HTML.
  - Each rail's result is trimmed to the card fields. The public search
    has no sort parameter, so `sort` is accepted but not used yet.
  - *Shop all* carries the query only: the search page restores `q` from
    the URL, not filters.
  - A stand-alone page's rails default to the page's own source.
  - A content page outside a site needs a `source` on every rail.
- **Templates and starter.**
  - Templates live in `lib/templates/pageTemplates.ts`. Their sample
    content is marked `placeholder`.
  - In a site, templates leave out the header, footer and announcement.
    Stand-alone, they leave out product rails.
  - *Start from "Home"* creates the site, then a Home page in it, then
    sets it as the site's home page.
- **Site theme.** Applying a theme package to a site sets the site's
  colours, fonts and theme CSS, which every page in the site uses. Section
  layouts are applied per page.
- **Styling reference.** `frontend/public/docs/styling.html` is generated
  by `npm run docs:styling`. A unit test fails when it is stale.
