# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Combine a shopper's filters with a source's fixed filter."""
from __future__ import annotations


def combine(user: dict[str, list[str]], fixed: dict[str, list[str]]) -> dict[str, list[str]] | None:
    """
    Fixed filters always apply. When both set the same field, only values in
    both survive. Returns None when that leaves no possible match, so the
    caller can skip the source instead of searching it unfiltered (an empty
    value list means "no filter" to the search layer).
    """
    out = {f: list(v) for f, v in user.items() if v}
    for field, values in fixed.items():
        if not values:
            continue
        if field in out:
            both = [v for v in out[field] if v in set(values)]
            if not both:
                return None
            out[field] = both
        else:
            out[field] = list(values)
    return out
