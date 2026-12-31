# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
A Site Builder page's cart page design (``PageConfig.cart_page``): the same
grid as the product page (rows, cells, boxes; see pdp_design.py), holding the
cart page's own components instead of product fields. Mirrors
sitebuilder/src/lib/cartpage/cartTypes.ts.
"""
from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from isp.models.custom_css import CustomCss
from isp.models.pdp_design import MAX_ROWS, PdpLook, PdpRow

CART_COMPONENTS = frozenset({
    "@cart-title", "@cart-lines", "@cart-summary", "@checkout",
    "@continue", "@cart-note", "@back", "@crumbs",
})


class CartPageOptions(BaseModel):
    """Texts and switches of the cart page's components."""
    title:          str = Field("Your cart", max_length=80)
    empty_text:     str = Field("Your cart is empty.", max_length=200)
    checkout_label: str = Field("Checkout", min_length=1, max_length=40)
    continue_label: str = Field("Continue shopping", min_length=1, max_length=40)
    note:           str = Field("", max_length=600)
    show_images:    bool = True
    compact:        bool = False
    sticky_summary: bool = True


class CartPageDesign(BaseModel):
    rows:       list[PdpRow] = Field(default_factory=list, max_length=MAX_ROWS)
    # Components' looks, by component id.
    looks:      dict[str, PdpLook] = Field(default_factory=dict, max_length=len(CART_COMPONENTS))
    # Extra CSS for the cart page only; compiled on save (routers/pages.py).
    custom_css: CustomCss | None = None
    options:    CartPageOptions = Field(default_factory=CartPageOptions)
    header:     bool = True
    footer:     bool = True

    @model_validator(mode="after")
    def _components(self) -> CartPageDesign:
        placed = [i for r in self.rows for c in r.cells for b in c.boxes for i in b.items]
        if len(set(placed)) != len(placed):
            raise ValueError("Each cart page component can be placed only once")
        if set(placed) - CART_COMPONENTS:
            raise ValueError("The cart page grid lists unknown components")
        if set(self.looks) - CART_COMPONENTS:
            raise ValueError("The cart page styles unknown components")
        return self
