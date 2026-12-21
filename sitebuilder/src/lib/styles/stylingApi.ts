// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The public styling API of published pages (docs/style.md §3): class names and
 * CSS variables custom CSS may rely on. Renaming or removing one is a breaking
 * change. The e2e override-contract test checks every class listed here, and
 * the styling reference page is generated from it.
 */

export interface PublicClass {
  name:        string;
  description: string;
}

export const PUBLIC_CLASSES: PublicClass[] = [
  { name: 'isp-page',              description: 'Page root; carries the CSS variables. Custom CSS is scoped to it.' },
  { name: 'isp-region--main',      description: 'Main column beside the aside (results and anything placed in main).' },
  { name: 'isp-section',           description: 'Wrapper of every section; has data-section, data-role, data-type, data-variant. Takes no box.' },
  { name: 'isp-announcement',      description: 'Announcement bar.' },
  { name: 'isp-header',            description: 'Header bar.' },
  { name: 'isp-header__logo',      description: 'Logo image and store name.' },
  { name: 'isp-header__search',    description: 'Header search box.' },
  { name: 'isp-hero',              description: 'Hero section.' },
  { name: 'isp-hero__title',       description: 'Hero title.' },
  { name: 'isp-hero__subtitle',    description: 'Hero subtitle.' },
  { name: 'isp-hero__media',       description: 'Hero image.' },
  { name: 'isp-filters',           description: 'Filters (sidebar variant: the aside panel).' },
  { name: 'isp-facets__group',     description: 'One facet field.' },
  { name: 'isp-facets__title',     description: 'Facet field heading.' },
  { name: 'isp-facets__item',      description: 'One facet value (checkbox + label).' },
  { name: 'isp-results__toolbar',  description: 'Result count, filters button and sort.' },
  { name: 'isp-results',           description: 'Product grid.' },
  { name: 'isp-card',              description: 'Product card.' },
  { name: 'isp-card__media',       description: 'Card image area.' },
  { name: 'isp-card__badge',       description: 'Card badge.' },
  { name: 'isp-card__body',        description: 'Card text area.' },
  { name: 'isp-card__subtitle',    description: 'Card subtitle (e.g. vendor).' },
  { name: 'isp-card__title',       description: 'Card title.' },
  { name: 'isp-card__price',       description: 'Card price.' },
  { name: 'isp-card__stock',       description: 'Stock label.' },
  { name: 'isp-pagination',        description: 'Pagination.' },
  { name: 'isp-footer',            description: 'Footer.' },
];

/** Classes of content sections (docs/style.md §6.2); checked on a content page. */
export const CONTENT_CLASSES: PublicClass[] = [
  { name: 'isp-info-strip',            description: 'Info strip (hours, address…). Modifier per variant: --inline, --cards.' },
  { name: 'isp-info-strip__item',      description: 'One info item.' },
  { name: 'isp-feature-cards',         description: 'Feature cards. Modifiers: --grid-2, --grid-3, --carousel.' },
  { name: 'isp-feature-cards__card',   description: 'One feature card.' },
  { name: 'isp-link-cards',            description: 'Link ("pathway") cards. Modifiers: --grid-2, --grid-4.' },
  { name: 'isp-link-cards__card',      description: 'One link card.' },
  { name: 'isp-image-text',            description: 'Image with text. Modifiers: --image-left, --image-right, --full-bleed.' },
  { name: 'isp-image-text__title',     description: 'Its title.' },
  { name: 'isp-event-list',            description: 'Event list. Modifiers: --numbered, --cards.' },
  { name: 'isp-event-list__item',      description: 'One event.' },
  { name: 'isp-product-rail',          description: 'Product rail (cards are isp-card). Modifiers: --row, --carousel, --grid.' },
  { name: 'isp-product-rail__title',   description: 'Rail title.' },
  { name: 'isp-product-rail__all',     description: '"Shop all" link.' },
  { name: 'isp-columns',               description: 'Columns container. Modifiers: --equal, --wide-left, --wide-right.' },
  { name: 'isp-columns__column',       description: 'One column; has data-column (1–4).' },
  { name: 'isp-content',               description: 'Text (markdown) section.' },
  { name: 'isp-banner',                description: 'Banner. Modifiers: --image, --text.' },
  { name: 'isp-banner__text',          description: 'Banner text.' },
  { name: 'isp-newsletter',            description: 'Newsletter sign-up. Modifiers: --inline, --card.' },
  { name: 'isp-spacer',                description: 'Empty space.' },
];

export interface PublicVariable {
  name:        string;
  description: string;
}

export const PUBLIC_VARIABLES: PublicVariable[] = [
  { name: '--accent',          description: 'Accent colour (buttons, links, focus).' },
  { name: '--on-accent',       description: 'Text on accent backgrounds.' },
  { name: '--bg',              description: 'Page background.' },
  { name: '--surface',         description: 'Cards, sidebar, header, search bar.' },
  { name: '--text',            description: 'Main text colour.' },
  { name: '--text-muted',      description: 'Secondary text.' },
  { name: '--border',          description: 'Borders and dividers.' },
  { name: '--font',            description: 'Body font stack.' },
  { name: '--font-heading',    description: 'Heading font stack (titles, section headings).' },
  { name: '--font-body',       description: 'Body font stack when headings use another font.' },
  { name: '--in-stock',        description: 'In-stock label colour.' },
  { name: '--low-stock',       description: 'Low-stock label colour.' },
  { name: '--sold-out',        description: 'Sold-out label colour.' },
  { name: '--radius-card',     description: 'Card corner radius.' },
  { name: '--btn-radius',      description: 'Button and input corner radius.' },
  { name: '--gap',             description: 'Grid gap.' },
  { name: '--section-pad',     description: 'Vertical padding between page areas.' },
  { name: '--content-max',     description: 'Maximum content width.' },
  { name: '--nav-bg',          description: 'Header background.' },
  { name: '--nav-fg',          description: 'Header text.' },
  { name: '--hero-bg',         description: 'Hero background (accent / custom heroes).' },
  { name: '--hero-fg',         description: 'Hero text (accent / custom heroes).' },
  { name: '--footer-bg',       description: 'Footer background.' },
  { name: '--footer-fg',       description: 'Footer text.' },
  { name: '--badge-bg',        description: 'Card badge background.' },
  { name: '--badge-fg',        description: 'Card badge text.' },
  { name: '--price-color',     description: 'Card price colour.' },
  { name: '--announce-bg',     description: 'Announcement bar background.' },
  { name: '--announce-fg',     description: 'Announcement bar text.' },
];
