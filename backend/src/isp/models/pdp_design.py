# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
A Site Builder page's product details page (PDP) design: a grid of rows, each
split into cells, each cell a stack of boxes, and which of the fields the
index's product API returns go in each box, in what order and how they look.

Stored on the page (``PageConfig.pdp``) for a page built on one index, and per
source tab (``TabConfig.pdp``) for a page built on a pipeline. The product API
itself (``routers/pdp.py``) decides which fields exist; a design can only
arrange them. A field in no box is not shown.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from isp.models.custom_css import CustomCss

PdpStyle = Literal["heading", "text", "price", "badge", "stock", "list", "gallery", "spec", "richtext", "link"]

MAX_PDP_FIELDS = 100
MAX_ROWS = 12
MAX_CELLS = 4
MAX_BOXES = 4
MIN_CELL_WIDTH = 10
# Padding and margin, in px.
MAX_SPACE = 120
MAX_LOOKS = MAX_PDP_FIELDS + 3
HexColour = Annotated[str, StringConstraints(pattern=r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")]
# Grid items that are not product fields: Add to cart, "← Back" and the breadcrumb.
CART_ITEM = "@cart"
BACK_ITEM = "@back"
CRUMBS_ITEM = "@crumbs"
PAGE_ITEMS = {CART_ITEM, BACK_ITEM, CRUMBS_ITEM}


class PdpPlacement(BaseModel):
    """How one field looks. Where it goes is set by the grid."""
    name:  str = Field(..., min_length=1, max_length=120)
    style: PdpStyle = "text"
    # Overrides the label set in ISP; empty = use ISP's label.
    label: str = Field("", max_length=60)


class PdpLookChange(BaseModel):
    """A tablet or mobile change to a look: only what is set changes (None =
    same as the bigger device), and 0 / "start" are values here. Same ranges
    as PdpLook. Rendered as media queries (sitebuilder pdpResponsive.ts)."""
    pad:        int | None = Field(None, ge=0, le=MAX_SPACE)
    margin:     int | None = Field(None, ge=0, le=MAX_SPACE)
    gap:        int | None = Field(None, ge=0, le=96)
    radius:     int | None = Field(None, ge=0, le=48)
    font_size:  int | None = Field(None, ge=0, le=72)
    item_width: int | None = Field(None, ge=0, le=100)
    min_height: int | None = Field(None, ge=0, le=800)
    color:      HexColour | None = None
    bg:         HexColour | None = None
    align:      Literal["start", "center", "end"] | None = None
    valign:     Literal["start", "center", "end"] | None = None


class PdpLook(BaseModel):
    """How a row, cell or component looks; unset (0 / None) = the theme's default.
    Only numbers in range, hex colours and fixed words, so it can only become
    these CSS properties. Mirrors sitebuilder/src/lib/pdp/pdpLook.ts."""
    pad:        int = Field(0, ge=0, le=MAX_SPACE)
    margin:     int = Field(0, ge=0, le=MAX_SPACE)
    gap:        int = Field(0, ge=0, le=96)
    radius:     int = Field(0, ge=0, le=48)
    font_size:  int = Field(0, ge=0, le=72)
    # % of its box (components); not `width`, which is a cell's column width.
    item_width: int = Field(0, ge=0, le=100)
    min_height: int = Field(0, ge=0, le=800)
    color:      HexColour | None = None
    bg:         HexColour | None = None
    align:      Literal["start", "center", "end"] | None = None
    valign:     Literal["start", "center", "end"] | None = None
    # Tablet and mobile changes; desktop is the values above.
    tablet:     PdpLookChange | None = None
    mobile:     PdpLookChange | None = None


class PdpBox(BaseModel):
    """One box in a cell; a cell stacks its boxes top to bottom."""
    # Field names (or CART_ITEM), top to bottom.
    items: list[str] = Field(default_factory=list, max_length=MAX_PDP_FIELDS + 1)
    # Draw the box as a card (border and surface colour).
    boxed: bool = False
    # How the box's items line up.
    align: Literal["start", "center", "end"] = "start"


class PdpCell(PdpLook):
    # Percent of the row; a row's cells add up to 100.
    width: int = Field(100, ge=MIN_CELL_WIDTH, le=100)
    boxes: list[PdpBox] = Field(default_factory=lambda: [PdpBox()], min_length=1, max_length=MAX_BOXES)

    @model_validator(mode="before")
    @classmethod
    def _one_box(cls, data: Any) -> Any:
        # A cell saved before boxes held its items directly: that is one box.
        if isinstance(data, dict) and "boxes" not in data and ("items" in data or "boxed" in data):
            data = {**data, "boxes": [{"items": data.get("items", []), "boxed": data.get("boxed", False)}]}
            data.pop("items", None)
            data.pop("boxed", None)
        return data


class PdpRow(PdpLook):
    cells: list[PdpCell] = Field(..., min_length=1, max_length=MAX_CELLS)

    @model_validator(mode="after")
    def _widths(self) -> PdpRow:
        if sum(c.width for c in self.cells) != 100:
            raise ValueError("A product page row's cell widths must add up to 100")
        return self


class PdpDesign(BaseModel):
    # Cards open this product page instead of the quick view or the store link.
    enabled:     bool = False
    fields:      list[PdpPlacement] = Field(default_factory=list, max_length=MAX_PDP_FIELDS)
    rows:        list[PdpRow] = Field(default_factory=list, max_length=MAX_ROWS)
    # Components' looks, by field name or page item id.
    looks:       dict[str, PdpLook] = Field(default_factory=dict, max_length=MAX_LOOKS)
    # Extra CSS for product pages only, after the page's own. Compiled on save
    # (routers/pages.py), like the page's custom CSS.
    custom_css:  CustomCss | None = None
    # Before Back and the breadcrumb were grid items, true drew them above the
    # grid; Site Builder turns such designs into a first row and saves False.
    breadcrumb:  bool = True
    # Mobile: keep Add to cart on screen while scrolling.
    sticky_cart: bool = False
    # The search page's header (announcement, logo, links, search, cart) and footer.
    header:      bool = True
    footer:      bool = True

    @model_validator(mode="after")
    def _consistent(self) -> PdpDesign:
        names = [f.name for f in self.fields]
        if len(set(names)) != len(names):
            raise ValueError("Each product page field can be listed only once")
        placed = [i for r in self.rows for c in r.cells for b in c.boxes for i in b.items]
        if len(set(placed)) != len(placed):
            raise ValueError("Each product page field can be placed only once")
        if set(placed) - set(names) - PAGE_ITEMS:
            raise ValueError("The product page grid lists fields the design does not have")
        if set(self.looks) - set(names) - PAGE_ITEMS:
            raise ValueError("The product page styles fields the design does not have")
        return self
