# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Validate a pipeline before it is saved. Returns human-readable errors."""
from __future__ import annotations

import re

from isp.services.domain.pipeline.merge import available
from isp.services.domain.pipeline.models import ALL_TAB, CARD_ROLES, Pipeline

MAX_SOURCES = 20
MAX_LABEL = 40
MAX_NAME = 80
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


def validate(p: Pipeline) -> list[str]:
    errors: list[str] = []
    if not p.name.strip():
        errors.append("Name is required")
    elif len(p.name) > MAX_NAME:
        errors.append(f"Name can be at most {MAX_NAME} characters")
    if not _SLUG.match(p.slug or ""):
        errors.append("Slug must be lowercase letters, digits and dashes (max 63)")
    if len(p.sources) > MAX_SOURCES:
        errors.append(f"A pipeline can have at most {MAX_SOURCES} sources")

    ids = [s.index_id for s in p.sources]
    if len(ids) != len(set(ids)):
        errors.append("Each source can be added only once")
    labels = [s.label.strip().lower() for s in p.sources]
    if any(not label for label in labels):
        errors.append("Every source needs a tab label")
    elif len(labels) != len(set(labels)):
        errors.append("Tab labels must be unique")
    if any(len(s.label) > MAX_LABEL for s in p.sources):
        errors.append(f"Tab labels can be at most {MAX_LABEL} characters")
    for s in p.sources:
        bad = sorted(set(s.card_mapping) - set(CARD_ROLES))
        if bad:
            errors.append(f"{s.label or s.index_id}: unknown card fields {', '.join(bad)}")
        if any(not isinstance(v, list) for v in s.fixed_filter.values()):
            errors.append(f"{s.label or s.index_id}: fixed filter values must be lists")

    st = p.settings
    enabled = {s.index_id for s in p.sources if s.enabled}
    if st.default_tab == ALL_TAB and not st.show_all_tab:
        errors.append("The default tab is All, but the All tab is hidden")
    elif st.default_tab != ALL_TAB and st.default_tab not in enabled:
        errors.append("The default tab must be All or an enabled source")
    if st.merge_strategy not in available():
        errors.append(f"Unknown merge strategy '{st.merge_strategy}'")
    if not 0.1 <= st.source_timeout_s <= 10:
        errors.append("Source timeout must be between 0.1 and 10 seconds")
    if not 1 <= st.max_concurrency <= 32:
        errors.append("Max concurrency must be between 1 and 32")
    if not 1 <= st.max_all_page <= 50:
        errors.append("Max All-tab page must be between 1 and 50")
    return errors
