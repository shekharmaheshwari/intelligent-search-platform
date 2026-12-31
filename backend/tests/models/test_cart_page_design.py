# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Cart page design (PageConfig.cart_page): only known components, each once, within limits."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from isp.models.cart_page_design import CartPageDesign
from isp.models.page import PageConfig


def _row(*items: str) -> dict:
    return {"cells": [{"width": 100, "boxes": [{"items": list(items)}]}]}


def test_default_design_is_valid_and_optional():
    assert PageConfig(index_id="i1").cart_page is None
    d = CartPageDesign()
    assert d.options.checkout_label == "Checkout" and d.header and d.footer


def test_known_components_are_kept():
    d = CartPageDesign(rows=[_row("@cart-lines", "@cart-summary", "@checkout")],
                       looks={"@checkout": {"pad": 8}})
    assert d.rows[0].cells[0].boxes[0].items == ["@cart-lines", "@cart-summary", "@checkout"]


@pytest.mark.parametrize("bad", [
    {"rows": [_row("price")]},
    {"rows": [_row("@checkout", "@checkout")]},
    {"looks": {"price": {"pad": 4}}},
    {"options": {"checkout_label": ""}},
    {"options": {"note": "x" * 601}},
    {"rows": [{"cells": [{"width": 60, "boxes": [{"items": []}]}]}]},
])
def test_invalid_designs_are_rejected(bad):
    with pytest.raises(ValidationError):
        CartPageDesign(**bad)


def test_pipeline_pages_can_have_a_cart_page():
    cfg = PageConfig(pipeline_id="p1", cart_page={"rows": [_row("@cart-lines")]})
    assert cfg.cart_page is not None
