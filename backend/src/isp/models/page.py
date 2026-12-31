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
from isp.models.nav_links import MAX_NAV_LINKS, NavLink
from isp.models.cart_page_design import CartPageDesign
from isp.models.pdp_design import PdpDesign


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
    desktop:  int = 3
    tablet:   int = 2
    mobile:   int = 1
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
    # Product details page for products from this tab's index. Not on the All tab:
    # a product opened from All uses its own source tab's design.
    pdp:    PdpDesign | None = None


class FeaturesConfig(BaseModel):
    """ISP search features shown on the published page (all opt-out)."""
    search_mode:      Literal["hybrid", "semantic", "lexical"] = "hybrid"
    show_mode_toggle: bool = False   # let shoppers switch hybrid/semantic/lexical
    ai_overview:      bool = True    # streamed /search/overview above the grid
    image_search:     bool = True    # camera button (only if the index has it enabled)
    sort:             bool = True    # relevance / price / popularity dropdown
    price_filter:     bool = True    # price-band facet on card.price_field
    quick_view:       bool = True    # card click opens a quick-view modal
    add_to_cart:      bool = False   # Add to cart on cards + cart icon in the header (routers/cart.py)


HEX = r"^#[0-9a-fA-F]{3,8}$"
# http(s) URL, or an uploaded raster/SVG logo stored inline as a data URL (~250 KB cap).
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
    font:         Literal["inter", "system", "dm_sans", "poppins", "lora", "playfair"] = "inter"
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


# Links a banner button may use: web pages, paths on this site, anchors and email.
SAFE_LINK = r"^(https?://\S+|/\S*|#[\w-]*|mailto:\S+)?$"
MAX_BANNERS = 8


class BannerContent(BaseModel):
    """A banner placed anywhere among the page's blocks: an image with text and an optional button."""
    layout:       Literal["image-right", "image-left", "background"] = "image-right"
    style:        Literal["light", "accent", "dark"] = "light"
    title:        str = Field("", max_length=120)
    text:         str = Field("", max_length=600)
    image:        str = Field("", max_length=350_000, pattern=IMAGE_SRC)
    image_alt:    str = Field("", max_length=200)
    button_label: str = Field("", max_length=40)
    button_url:   str = Field("", max_length=2_000, pattern=SAFE_LINK)


class Block(BaseModel):
    id:      str = Field(..., max_length=64)
    type:    str   # nav | search | grid | footer | banner
    visible: bool = True
    banner:  BannerContent | None = None   # banner blocks only


class PageConfig(BaseModel):
    # A page searches one index, or one pipeline (several indexes, a tab each).
    index_id:     str = ""
    pipeline_id:  str = ""
    page_title:   str = "Search"
    slug:         str = ""
    accent_color: str = "#6366f1"
    logo_text:    str = ""
    # Header links, left to right.
    nav_links:    list[NavLink] = Field(default_factory=list, max_length=MAX_NAV_LINKS)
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
    # Page custom CSS/SCSS; compiled on save by the pages router (only `compiled` is served).
    custom_css:  CustomCss | None = None
    # Product details page (pages built on one index; pipeline pages set it per tab).
    pdp:         PdpDesign | None = None
    # Cart page (/p/<slug>/cart); None = the default layout.
    cart_page:   CartPageDesign | None = None


    @model_validator(mode="after")
    def _banners(self) -> PageConfig:
        if sum(b.type == "banner" for b in self.blocks) > MAX_BANNERS:
            raise ValueError(f"A page can have at most {MAX_BANNERS} banners")
        if len({b.id for b in self.blocks}) != len(self.blocks):
            raise ValueError("Each block needs its own id")
        return self

    @model_validator(mode="after")
    def _one_source(self) -> PageConfig:
        if bool(self.index_id) == bool(self.pipeline_id):
            raise ValueError("A page needs either an index_id or a pipeline_id (not both)")
        return self

    @model_validator(mode="after")
    def _pdp_place(self) -> PageConfig:
        if self.pdp is not None and self.pipeline_id:
            raise ValueError("Pipeline pages set a product page per tab")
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
            if key == "all" and tab.pdp is not None:
                raise ValueError("Products opened from the All tab use their own tab's product page")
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
