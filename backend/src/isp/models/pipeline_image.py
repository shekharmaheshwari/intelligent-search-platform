# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""API schemas for image search on a pipeline."""
from __future__ import annotations

from pydantic import BaseModel, Field

from isp.models.search import ImageSearchRequest


class PipelineImageSearchRequest(ImageSearchRequest):
    tab: str | None = Field(None, description="'all' or a source index id; default from settings.")


class PipelineImageAvailability(BaseModel):
    enabled: bool
    sources: list[str] = Field(default_factory=list,
                               description="Source index ids whose product images can be searched.")
