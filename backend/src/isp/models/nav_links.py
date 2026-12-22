# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Links shown in a Site Builder page's header (Home, Shop, Contact …)."""
from __future__ import annotations

from pydantic import BaseModel, Field

# Same rule as banner buttons: web pages, paths on this site, anchors and email.
NAV_LINK_URL = r"^(https?://\S+|/\S*|#[\w-]*|mailto:\S+)?$"
MAX_NAV_LINKS = 12


class NavLink(BaseModel):
    label: str = Field(..., min_length=1, max_length=40)
    url:   str = Field("", max_length=2_000, pattern=NAV_LINK_URL)
