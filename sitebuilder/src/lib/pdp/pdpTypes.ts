// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Product details page (PDP) design, saved on a page (``PageConfig.pdp``) or,
 * on a pipeline page, per source tab (``TabConfig.pdp``). Mirrors
 * backend/src/isp/models/pdp_design.py.
 *
 * The page is a grid: rows split into cells, and each cell into boxes stacked
 * top to bottom. Each box lists the fields (and the Add to cart button) it
 * shows. A field in no box is hidden.
 */

import type { CustomCss } from '../styles/customCss.js';

export type PdpStyle = 'heading' | 'text' | 'price' | 'badge' | 'stock' | 'list' | 'gallery' | 'spec' | 'richtext' | 'link';

/** How one field looks; where it goes is set by the grid. */
export interface PdpPlacement {
  name:  string;
  style: PdpStyle;
  /** Overrides ISP's label; '' = ISP's label. */
  label: string;
}

/** One box in a cell: items top to bottom, optionally drawn as a card. */
export interface PdpBox {
  /** Field names (or CART_ITEM), top to bottom. */
  items: string[];
  /** Drawn as a card. */
  boxed: boolean;
  /** Items line up left, centre or right ('start' when not set). */
  align?: PdpAlign;
}

export type PdpAlign = 'start' | 'center' | 'end';

export interface PdpCell extends PdpLook {
  /** Percent of the row; a row's cells add up to 100. */
  width: number;
  /** Boxes stacked top to bottom (1–GRID.maxBoxes). */
  boxes: PdpBox[];
}

export interface PdpRow extends PdpLook { cells: PdpCell[] }

/**
 * How a row, cell or component looks (pdpLook.ts). Every key is optional;
 * unset means the theme's default. Rows and cells carry it on themselves,
 * components in PdpDesign.looks.
 */
export interface PdpLook {
  /** px */
  pad?: number; margin?: number; gap?: number; radius?: number; font_size?: number; min_height?: number;
  /** % of the box (components). Not `width`: a cell's width is its column. */
  item_width?: number;
  /** #rgb or #rrggbb */
  color?: string; bg?: string;
  align?: 'start' | 'center' | 'end';
  valign?: 'start' | 'center' | 'end';
  /** Tablet and mobile changes to these values (pdpResponsive.ts). Here 0 and 'start' are values, not "unset". */
  tablet?: PdpLook;
  mobile?: PdpLook;
}

/** What a ⚙ in the preview opened. */
export type LookRef = { kind: 'row'; row: number } | { kind: 'cell'; row: number; cell: number } | { kind: 'item'; id: string };

export interface PdpDesign {
  /** Cards open this product page instead of the quick view or the store link. */
  enabled:     boolean;
  fields:      PdpPlacement[];
  rows:        PdpRow[];
  /** Components' looks, by field name (or page item id). */
  looks?:      Record<string, PdpLook>;
  /** Extra CSS for product pages only, after the page's own (compiled by ISP). */
  custom_css?: CustomCss | null;
  /**
   * Before Back and the breadcrumb were components: true put them above the
   * grid. Such designs get them as a first row (see withNavRow), then this is false.
   */
  breadcrumb:  boolean;
  sticky_cart: boolean;
  /** The search page's header (announcement, logo, links, search, cart) and footer. */
  header:      boolean;
  footer:      boolean;
}

/** A box's address in the grid. */
export interface CellRef { row: number; cell: number; box: number }

/** A change made by dragging in the builder preview. */
export type PdpEdit =
  | { kind: 'place'; id: string; to: CellRef; before: string | null }
  | { kind: 'width'; row: number; cell: number; width: number }
  | { kind: 'remove'; id: string }
  | { kind: 'settings'; target: LookRef };

/** A field the index's product API returns (from ISP's PDP tab). */
export interface PdpSourceField {
  name:  string;
  label: string;
  /** text | number | bool | list | object | '' */
  type:  string;
}

/** ``GET /v1/indexes/{id}/products/{docId}``. */
export interface PdpProduct {
  index_id: string;
  product:  Record<string, unknown>;
  labels:   Record<string, string>;
}

/** The Add to cart button, placed in the grid like a field. */
export const CART_ITEM = '@cart';
/** "← Back" to the search the shopper came from. */
export const BACK_ITEM = '@back';
/** The trail: store › tab › product. */
export const CRUMBS_ITEM = '@crumbs';
/** Grid items that are not product fields, with their names in the designer. */
export const PAGE_ITEMS: { id: string; label: string }[] = [
  { id: BACK_ITEM, label: 'Back link' },
  { id: CRUMBS_ITEM, label: 'Breadcrumb' },
  { id: CART_ITEM, label: 'Add to cart' },
];
export const isPageItem = (id: string) => PAGE_ITEMS.some(i => i.id === id);
export const GRID = { maxRows: 12, maxCells: 4, maxBoxes: 4, minWidth: 10 };

export type PdpPreset = 'image-left' | 'image-right' | 'stacked' | 'three-column';
export const PRESETS: { key: PdpPreset; label: string }[] = [
  { key: 'image-left',   label: 'Image left' },
  { key: 'image-right',  label: 'Image right' },
  { key: 'stacked',      label: 'Stacked' },
  { key: 'three-column', label: '3 columns' },
];

export const STYLES: { key: PdpStyle; label: string }[] = [
  { key: 'heading',  label: 'Heading' },
  { key: 'text',     label: 'Text' },
  { key: 'price',    label: 'Price' },
  { key: 'badge',    label: 'Badge' },
  { key: 'stock',    label: 'Stock' },
  { key: 'list',     label: 'Bullet list' },
  { key: 'gallery',  label: 'Image gallery' },
  { key: 'spec',     label: 'Spec row' },
  { key: 'richtext', label: 'Paragraph' },
  { key: 'link',     label: 'Link' },
];
