# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
What custom CSS may contain (docs/style.md §4.2–4.3). Allow-lists, not block-lists.
"""
from __future__ import annotations

import re

# Input and output limits.
MAX_SOURCE_BYTES   = 50_000
MAX_COMPILED_BYTES = 100_000
MAX_RULES          = 2_000
MAX_NESTING        = 10
MAX_DATA_URL_BYTES = 200_000

# At-rules custom CSS may use. Everything else is rejected.
ALLOWED_AT_RULES = {"media", "supports", "container", "keyframes", "font-face", "layer"}

# Declarations that are global by design and can't be scoped to one page.
REJECTED_PROPERTIES = {
    "view-transition-name", "anchor-name", "position-anchor", "anchor-scope",
    "behavior", "-moz-binding",
}

# Functions whose arguments are URLs.
URL_FUNCTIONS = {"url", "src", "image", "image-set", "-webkit-image-set", "cross-fade"}
REJECTED_FUNCTIONS = {"expression", "env"}

# url() targets: ISP-hosted uploads, or a small inline image. External https URLs are
# rejected in CSS — they could track visitors or change after review (§4.3).
_ASSET  = re.compile(r"^/v1/assets/[A-Za-z0-9_-]{1,64}$")
_DATA   = re.compile(r"^data:image/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$")
_FONT   = re.compile(r"^/v1/assets/[A-Za-z0-9_-]{1,64}$")

# Text that must never reach a <style> element, checked on the final output.
UNSAFE_OUTPUT = re.compile(r"<\s*/|<!--|-->|<\s*!|javascript\s*:", re.IGNORECASE)


def url_allowed(url: str, *, font: bool = False) -> bool:
    url = url.strip()
    if font:
        return bool(_FONT.match(url))
    if _ASSET.match(url):
        return True
    return bool(_DATA.match(url)) and len(url) <= MAX_DATA_URL_BYTES
