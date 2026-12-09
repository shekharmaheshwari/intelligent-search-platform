# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Merge strategies for the pipeline "All" tab. Look one up with `get_strategy`."""
from isp.services.domain.pipeline.merge.registry import (
    available,
    get_strategy,
    register,
)

__all__ = ["available", "get_strategy", "register"]
