# Copyright 2026 Shekhar Maheshwari & Vipin Mishra
# SPDX-License-Identifier: Apache-2.0

"""
Pydantic models for Site Builder pages.

A page's whole look and behaviour lives in ``PageConfig``, persisted as JSON in
the ``site_pages.config`` JSONB column. Pydantic drops unknown keys, so every
setting the Site Builder UI saves must exist here — and new fields must have
defaults so pages saved before them still load.
"""
from __future__ import annotations

import re
from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator

from isp.models.custom_css import CustomCss
from isp.models.page_layout import PageLayout
from isp.services.infra.site_layout import LayoutError, validate_layout
from isp.services.infra.site_layout.rails import rails_without_source


class CardConfig(BaseModel):
    image_field:    str = "images"
    title_field:    str = "title"
    price_field:    str = "price"
    subtitle_field: str = ""
    badge_field:    str = ""
    url_field:      str = ""
    show_price:     bool = True
    show_in_stock:  bool = True


class GridConfig(BaseModel):
    desktop:  int = Field(3, ge=1, le=5)
    tablet:   int = Field(2, ge=1, le=3)
    mobile:   int = Field(1, ge=1, le=2)
    per_page: int = 12


class ChatConfig(BaseModel):
    enabled:     bool = False
    title:       str  = "Assistant"
    placeholder: str  = "Ask anything…"
    starters:    list[str] = Field(default_factory=list)
    # Typeahead in the chat input; picking a suggestion runs a direct search
    # instead of an LLM /chat call.
    suggestions: bool = True


# A pipeline page's tab key: "all" or a source's index id.
TAB_KEY = r"^[A-Za-z0-9_-]{1,64}$"
MAX_TABS = 21          # the All tab + a pipeline's 20 sources


class TabConfig(BaseModel):
    """Per-tab settings on a pipeline page."""
    # Sidebar facets on this tab. None = every facet field of that source
    # (the All tab always uses the page's `facets`).
    facets: list[str] | None = None
    # Chat on this tab, answered from that source's index. Not on the All tab.
    chat:   ChatConfig = Field(default_factory=ChatConfig)


class FeaturesConfig(BaseModel):
    """ISP search features shown on the published page (all opt-out)."""
    search_mode:      Literal["hybrid", "semantic", "lexical"] = "hybrid"
    show_mode_toggle: bool = False   # let shoppers switch hybrid/semantic/lexical
    ai_overview:      bool = True    # streamed /search/overview above the grid
    image_search:     bool = True    # camera button (only if the index has it enabled)
    sort:             bool = True    # relevance / price / popularity dropdown
    price_filter:     bool = True    # price-band facet on card.price_field
    quick_view:       bool = True    # card click opens a quick-view modal


HEX = r"^#[0-9a-fA-F]{3,8}$"
# http(s) URL, or an uploaded raster/SVG logo stored inline as a data URL (~250 KB cap).
FontKey = Literal["inter", "system", "dm_sans", "poppins", "lora", "playfair",
                  "oswald", "work_sans", "anonymous_pro", "inter_tight", "space_grotesk"]
HEX_OR_EMPTY = r"^(#[0-9a-fA-F]{3,8})?$"

IMAGE_SRC = r"^(https?://\S+|data:image/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/=]+)?$"


class ThemeConfig(BaseModel):
    """Look of the published page. Defaults reproduce the built-in style."""
    # brand
    logo_image:     str = Field("", max_length=350_000, pattern=IMAGE_SRC)
    logo_height:    int = Field(32, ge=16, le=72)
    # header items, each shown/hidden on its own
    show_logo:      bool = True        # logo image (when one is set)
    show_logo_text: bool = True        # store name
    # announcement bar above the nav ("" = hidden)
    announcement:       str = Field("", max_length=200)
    announcement_style: Literal["accent", "dark", "light", "custom"] = "accent"
    announce_bg:        str = Field("#111827", pattern=HEX)
    announce_fg:        str = Field("#ffffff", pattern=HEX)
    # hero around the main search bar
    hero_title:    str = Field("", max_length=120)
    hero_subtitle: str = Field("", max_length=240)
    hero_style:    Literal["gradient", "plain", "accent", "image", "custom"] = "gradient"
    hero_bg:       str = Field("#eef2ff", pattern=HEX)
    hero_fg:       str = Field("#111827", pattern=HEX)
    hero_image:    str = Field("", max_length=2_000, pattern=IMAGE_SRC)
    # details
    button_shape: Literal["pill", "rounded", "square"] = "pill"
    price_color:  Literal["text", "accent", "custom"] = "text"
    price_hex:    str = Field("#111827", pattern=HEX)
    badge_style:  Literal["light", "accent", "dark", "custom"] = "light"
    badge_bg:     str = Field("#ffffff", pattern=HEX)
    badge_fg:     str = Field("#111827", pattern=HEX)
    footer_style: Literal["light", "dark", "accent", "custom"] = "light"
    footer_bg:    str = Field("#111827", pattern=HEX)
    footer_fg:    str = Field("#e5e7eb", pattern=HEX)
    # page
    page_width:   Literal["narrow", "standard", "wide", "full"] = "wide"
    side_padding: Literal["none", "small", "normal"] = "normal"   # gutter left/right of the content
    background:   str = Field("#f7f7f9", pattern=HEX)
    surface:      str = Field("#ffffff", pattern=HEX)   # cards, sidebar, nav, search bar
    text_color:   str = Field("#111827", pattern=HEX)
    font:         FontKey = "inter"
    density:      Literal["compact", "comfortable"] = "comfortable"
    nav_search:   bool = True          # compact search box in the header
    nav_style:    Literal["light", "accent", "custom"] = "light"
    nav_bg:       str = Field("#111827", pattern=HEX)
    nav_fg:       str = Field("#ffffff", pattern=HEX)
    # card
    card_style:   Literal["bordered", "shadow", "flat"] = "bordered"
    card_radius:  int = Field(14, ge=0, le=24)
    image_ratio:  Literal["square", "portrait", "landscape"] = "square"
    image_fit:    Literal["cover", "contain"] = "contain"
    title_lines:  int = Field(2, ge=1, le=3)
    text_align:   Literal["left", "center"] = "left"
    hover_effect: bool = True
    # type and details (docs/style.md §3); defaults keep the look above
    font_heading:   FontKey | Literal[""] = ""        # "" = use `font`
    font_body:      FontKey | Literal[""] = ""
    eyebrow_case:   Literal["upper", "none"] = "upper"
    chip_style:     Literal["outline", "filled", "soft"] = "outline"
    filter_bar_bg:  str = Field("", pattern=HEX_OR_EMPTY)   # "" = surface
    badge_position: Literal["top-left", "top-right", "bottom-left"] = "top-left"
    in_stock:       str = Field("#15803d", pattern=HEX)
    low_stock:      str = Field("#b45309", pattern=HEX)
    sold_out:       str = Field("#b91c1c", pattern=HEX)
    card_layout:    Literal["standard", "image-only"] = "standard"


class Block(BaseModel):
    id:      str
    type:    str   # nav | search | grid | footer
    visible: bool = True


class PageConfig(BaseModel):
    # A page searches one index, or one pipeline (several indexes, a tab each).
    index_id:     str = ""
    pipeline_id:  str = ""
    page_title:   str = "Search"
    slug:         str = ""
    accent_color: str = "#6366f1"
    logo_text:    str = ""
    facets:       list[str] = Field(default_factory=list)
    card:         CardConfig = Field(default_factory=CardConfig)
    grid:         GridConfig = Field(default_factory=GridConfig)
    chat:         ChatConfig = Field(default_factory=ChatConfig)
    features:     FeaturesConfig = Field(default_factory=FeaturesConfig)
    theme:        ThemeConfig = Field(default_factory=ThemeConfig)
    # Pipeline pages only: settings per tab, keyed by source index id.
    tabs:         dict[str, TabConfig] = Field(default_factory=dict)
    blocks:      list[Block] = Field(default_factory=lambda: [
        Block(id="nav",    type="nav"),
        Block(id="search", type="search"),
        Block(id="grid",   type="grid"),
        Block(id="footer", type="footer"),
    ])
    footer_text: str = ""
    # Sections in regions (docs/style.md §2). None = derived from `blocks` and the
    # theme's hero/announcement settings, as pages saved before layouts are.
    layout:      PageLayout | None = None
    # Page-level custom CSS (docs/style.md §4); compiled on save by the pages router.
    custom_css:  CustomCss | None = None
    # CSS of the applied theme package (isp-theme layer); compiled on save like custom_css.
    theme_css:   CustomCss | None = None
    # Sites (docs/style.md §6): a content page has no index or pipeline and no results.
    kind:          Literal["search", "content"] = "search"
    site_id:       str = Field("", max_length=64)
    # Roles of the site's shared sections (header, footer…) hidden on this page.
    hidden_shared: list[str] = Field(default_factory=list, max_length=10)
    # The template the page was started from: "builtin:<id>" or "saved:<id>" (a copy; for linking back).
    template_id:   str = Field("", max_length=80)


    @model_validator(mode="after")
    def _layout(self) -> PageConfig:
        if self.layout is not None:
            try:
                validate_layout(self.layout.section_dicts(), kind=self.kind, aside=self.layout.aside)
            except LayoutError as e:
                raise ValueError(f"Invalid layout: {e}") from None
        return self

    @model_validator(mode="after")
    def _one_source(self) -> PageConfig:
        if self.kind == "content":
            if self.index_id or self.pipeline_id:
                raise ValueError("A content page has no index or pipeline (product rails name their own source)")
            if self.layout is None:
                raise ValueError("A content page needs a layout")
            # In a site, rails fall back to the site's default source (checked with the site).
            if not self.site_id and (ids := rails_without_source(self.layout.section_dicts())):
                raise ValueError(f"Product rail '{ids[0]}' needs a source on a page outside a site")
            return self
        if bool(self.index_id) == bool(self.pipeline_id):
            raise ValueError("A page needs either an index_id or a pipeline_id (not both)")
        return self

    @model_validator(mode="after")
    def _tabs(self) -> PageConfig:
        if not self.tabs:
            return self
        if not self.pipeline_id:
            raise ValueError("Tab settings are only for pages built on a pipeline")
        if len(self.tabs) > MAX_TABS:
            raise ValueError(f"At most {MAX_TABS} tabs can have settings")
        for key, tab in self.tabs.items():
            if not re.match(TAB_KEY, key):
                raise ValueError(f"Invalid tab key '{key}'")
            if key == "all" and tab.chat.enabled:
                raise ValueError("Chat answers from one index, so the All tab can't have it")
        return self


class CreatePageRequest(BaseModel):
    config: PageConfig


class PageRecord(BaseModel):
    id:          str
    index_id:    str = ""
    pipeline_id: str = ""
    slug:        str
    config:     PageConfig
    url:        str = ""          # public URL of the published page
    created_at: str = ""
    updated_at: str = ""
