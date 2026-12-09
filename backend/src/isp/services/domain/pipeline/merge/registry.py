# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Name → merge strategy. Adding a strategy is a new module plus one register call."""
from __future__ import annotations

from isp.services.domain.pipeline.merge.interleave import interleave
from isp.services.domain.pipeline.merge.rrf import rrf
from isp.services.domain.pipeline.ports import MergeStrategy

_STRATEGIES: dict[str, MergeStrategy] = {"rrf": rrf, "interleave": interleave}


class UnknownStrategy(ValueError):
    pass


def register(name: str, strategy: MergeStrategy) -> None:
    _STRATEGIES[name] = strategy


def get_strategy(name: str) -> MergeStrategy:
    try:
        return _STRATEGIES[name]
    except KeyError:
        raise UnknownStrategy(f"Unknown merge strategy '{name}'. Available: {', '.join(available())}") from None


def available() -> list[str]:
    return sorted(_STRATEGIES)
