# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Site Builder page layout: regions and sections (see docs/style.md §2).

``rules.json`` is the single description of section types, the regions they
may sit in and how many a page may have. The Site Builder ships an identical
copy (``sitebuilder/src/lib/layout/rules.json``); a test keeps them in step.
The backend's check (``validate.py``) is authoritative.
"""
from isp.services.infra.site_layout.validate import LayoutError, RULES, validate_layout

__all__ = ["LayoutError", "RULES", "validate_layout"]
