# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Product page designs saved on Site Builder pages."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from isp.models.page import PageConfig
from isp.models.pdp_design import PdpDesign

FIELDS = [
    {"name": "images", "style": "gallery"},
    {"name": "title", "style": "heading", "label": "Name"},
    {"name": "price", "style": "price"},
]
DESIGN = {"enabled": True, "fields": FIELDS, "rows": [
    {"cells": [{"width": 60, "boxes": [{"items": ["images"]}]},
               {"width": 40, "boxes": [{"items": ["title"]}, {"items": ["price", "@cart"], "boxed": True}]}]},
    {"cells": [{"items": []}]},
]}


def test_defaults_and_round_trip():
    d = PdpDesign()
    assert (d.enabled, d.rows, d.breadcrumb, d.sticky_cart, d.header, d.footer) == (False, [], True, False, True, True)
    saved = PageConfig(index_id="abc", pdp=DESIGN)
    assert [c.width for c in saved.pdp.rows[0].cells] == [60, 40]
    right = saved.pdp.rows[0].cells[1].boxes
    assert [b.items for b in right] == [["title"], ["price", "@cart"]]
    assert [b.boxed for b in right] == [False, True]
    assert saved.pdp.rows[1].cells[0].width == 100
    assert len(saved.pdp.rows[1].cells[0].boxes) == 1
    assert PageConfig(index_id="abc").pdp is None            # older pages load unchanged


def _rows(*cells):
    return [{"cells": list(cells)}]


@pytest.mark.parametrize("bad", [
    {"fields": [{"name": "a"}, {"name": "a"}]},                                    # listed twice
    {"fields": [{"name": "a", "style": "blink"}]},                                 # unknown style
    {"fields": [{"name": ""}]},
    {"fields": [{"name": "a", "label": "x" * 61}]},
    {"fields": FIELDS, "rows": _rows({"width": 60, "items": ["title"]}, {"width": 30})},          # widths ≠ 100
    {"fields": FIELDS, "rows": _rows({"width": 5}, {"width": 95})},                                # too narrow
    {"fields": FIELDS, "rows": _rows({"width": 50, "items": ["title"]}, {"width": 50, "items": ["title"]})},  # twice
    {"fields": FIELDS, "rows": _rows({"items": ["ghost"]})},                                        # unknown field
    {"fields": FIELDS, "rows": _rows(*[{"width": 20}] * 5)},                                        # > 4 cells
    {"fields": FIELDS, "rows": [{"cells": []}]},
    {"fields": FIELDS, "rows": _rows({"boxes": []})},                                               # no box
    {"fields": FIELDS, "rows": _rows({"boxes": [{}] * 5})},                                         # > 4 boxes
    {"fields": FIELDS, "rows": _rows({"boxes": [{"items": ["title"]}, {"items": ["title"]}]})},    # twice in a cell
])
def test_rejects_bad_designs(bad):
    with pytest.raises(ValidationError):
        PdpDesign(**bad)


def test_cells_saved_before_boxes_become_one_box():
    d = PdpDesign(fields=FIELDS, rows=_rows({"width": 100, "items": ["title", "@cart"], "boxed": True}))
    [box] = d.rows[0].cells[0].boxes
    assert (box.items, box.boxed) == (["title", "@cart"], True)
    assert "items" not in d.model_dump()["rows"][0]["cells"][0]


def test_back_breadcrumb_and_alignment():
    d = PdpDesign(fields=FIELDS, rows=_rows({"boxes": [{"items": ["@back", "@crumbs"], "align": "end"}]}))
    box = d.rows[0].cells[0].boxes[0]
    assert (box.items, box.align) == (["@back", "@crumbs"], "end")
    assert PdpDesign(fields=FIELDS, rows=_rows({"items": ["title"]})).rows[0].cells[0].boxes[0].align == "start"
    with pytest.raises(ValidationError):
        PdpDesign(fields=FIELDS, rows=_rows({"boxes": [{"align": "justify"}]}))
    with pytest.raises(ValidationError):
        PdpDesign(fields=FIELDS, rows=_rows({"items": ["@other"]}))


def test_row_and_cell_spacing():
    d = PdpDesign(fields=FIELDS, rows=[{"pad": 16, "margin": 8, "cells": [{"pad": 24, "items": ["title"]}]}])
    assert (d.rows[0].pad, d.rows[0].margin, d.rows[0].cells[0].pad, d.rows[0].cells[0].margin) == (16, 8, 24, 0)
    for bad in ({"pad": -1}, {"margin": 121}):
        with pytest.raises(ValidationError):
            PdpDesign(fields=FIELDS, rows=[{**bad, "cells": [{}]}])


def test_looks_on_rows_cells_and_components():
    d = PdpDesign(fields=FIELDS, rows=[{"bg": "#fafafa", "valign": "center", "cells": [{"radius": 12, "color": "#123", "items": ["title"]}]}],
                  looks={"title": {"font_size": 40, "align": "center"}, "@cart": {"item_width": 50}})
    assert (d.rows[0].bg, d.rows[0].valign, d.rows[0].cells[0].radius) == ("#fafafa", "center", 12)
    assert (d.looks["title"].font_size, d.looks["@cart"].item_width) == (40, 50)
    for bad in (
        {"rows": [{"bg": "red; position:fixed", "cells": [{}]}]},     # not a hex colour
        {"rows": [{"cells": [{"min_height": 5000}]}]},
        {"looks": {"title": {"font_size": 400}}},
        {"looks": {"ghost": {"pad": 4}}},                               # not a field
    ):
        with pytest.raises(ValidationError):
            PdpDesign(fields=FIELDS, **bad)


def test_pipeline_pages_design_per_source_tab_only():
    ok = PageConfig(pipeline_id="p1", tabs={"idx1": {"pdp": DESIGN}})
    assert ok.tabs["idx1"].pdp.enabled is True
    with pytest.raises(ValidationError, match="per tab"):
        PageConfig(pipeline_id="p1", pdp=DESIGN)
    with pytest.raises(ValidationError, match="own tab"):
        PageConfig(pipeline_id="p1", tabs={"all": {"pdp": DESIGN}})


# ── Tablet and mobile looks ──────────────────────────────────────────────────

def test_look_keeps_tablet_and_mobile_changes():
    from isp.models.pdp_design import PdpLook
    look = PdpLook.model_validate({"pad": 24, "tablet": {"pad": 12}, "mobile": {"pad": 0, "align": "start"}})
    assert look.pad == 24 and look.tablet.pad == 12 and look.tablet.margin is None
    assert look.mobile.pad == 0 and look.mobile.align == "start"


def test_look_change_rejects_out_of_range_and_bad_colour():
    import pytest
    from pydantic import ValidationError
    from isp.models.pdp_design import PdpLook
    with pytest.raises(ValidationError):
        PdpLook.model_validate({"mobile": {"pad": 999}})
    with pytest.raises(ValidationError):
        PdpLook.model_validate({"tablet": {"bg": "red;display:none"}})
