// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The page grid shared by the product and cart page designers: rows split into
 * cells, each cell a stack of boxes, each box a list of component ids. A row,
 * cell or component can carry a look (spacing, colours, alignment) with its
 * own tablet and mobile changes.
 */

/** One box in a cell: items top to bottom, optionally drawn as a card. */
export interface LayoutBox {
  /** Component ids, top to bottom. */
  items: string[];
  /** Drawn as a card. */
  boxed: boolean;
  /** Items line up left, centre or right ('start' when not set). */
  align?: LayoutAlign;
}

export type LayoutAlign = 'start' | 'center' | 'end';

export interface LayoutCell extends LayoutLook {
  /** Percent of the row; a row's cells add up to 100. */
  width: number;
  /** Boxes stacked top to bottom (1–GRID.maxBoxes). */
  boxes: LayoutBox[];
}

export interface LayoutRow extends LayoutLook { cells: LayoutCell[] }

/**
 * How a row, cell or component looks (layoutLook.ts). Every key is optional;
 * unset means the theme's default. Rows and cells carry it on themselves,
 * components in a design's looks.
 */
export interface LayoutLook {
  /** px */
  pad?: number; margin?: number; gap?: number; radius?: number; font_size?: number; min_height?: number;
  /** % of the box (components). Not `width`: a cell's width is its column. */
  item_width?: number;
  /** #rgb or #rrggbb */
  color?: string; bg?: string;
  align?: 'start' | 'center' | 'end';
  valign?: 'start' | 'center' | 'end';
  /** Tablet and mobile changes to these values (layoutResponsive.ts). Here 0 and 'start' are values, not "unset". */
  tablet?: LayoutLook;
  mobile?: LayoutLook;
}

/** What a ⚙ in the preview opened. */
export type LookRef = { kind: 'row'; row: number } | { kind: 'cell'; row: number; cell: number } | { kind: 'item'; id: string };

/** A box's address in the grid. */
export interface CellRef { row: number; cell: number; box: number }

/** Grid limits. */
export const GRID = { maxRows: 12, maxCells: 4, maxBoxes: 4, minWidth: 10 };

/** A change made by dragging in the builder preview. */
export type LayoutEdit =
  | { kind: 'place'; id: string; to: CellRef; before: string | null }
  | { kind: 'width'; row: number; cell: number; width: number }
  | { kind: 'remove'; id: string }
  | { kind: 'settings'; target: LookRef };
