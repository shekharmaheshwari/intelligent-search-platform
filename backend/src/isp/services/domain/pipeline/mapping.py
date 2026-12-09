# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Card field mapping: read each card role (title, price, image …) from a
source's own field names, so every tab renders the same product card.
"""
from __future__ import annotations

import re
from typing import Any

from isp.services.domain.pipeline.models import CARD_ROLES

_SEGMENT = re.compile(r"^([^\[\]]+)((?:\[\d+\])*)$")
_INDEX = re.compile(r"\[(\d+)\]")


def resolve_path(doc: Any, path: str) -> Any:
    """Read a dot path with optional list indexes, e.g. ``price.amount`` or
    ``images[0]``. Returns None when any step is missing."""
    if not path:
        return None
    cur = doc
    for part in path.split("."):
        m = _SEGMENT.match(part)
        if not m or not isinstance(cur, dict):
            return None
        cur = cur.get(m.group(1))
        for idx in _INDEX.findall(m.group(2)):
            if not isinstance(cur, list) or int(idx) >= len(cur):
                return None
            cur = cur[int(idx)]
    return cur


def card_for(doc: dict, mapping: dict[str, str]) -> dict[str, Any]:
    """Card values for every role. An unmapped role falls back to a field of
    the same name, so sources that already use standard names need no mapping."""
    return {role: resolve_path(doc, mapping.get(role) or role) for role in CARD_ROLES}
