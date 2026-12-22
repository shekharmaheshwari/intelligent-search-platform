# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/site-css — compile custom CSS for the Site Builder editor's preview.

Runs the same pipeline as saving a page (``isp.services.infra.custom_css``), so
the preview shows exactly what will be published. Admin only (not whitelisted
in ``isp.auth.middleware``).
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter
from pydantic import BaseModel

from isp.models.custom_css import CustomCss, compiled_css
from isp.services.infra.custom_css import Owner

router = APIRouter(prefix="/site-css", tags=["site-builder"])


class PreviewRequest(CustomCss):
    owner: Owner = "page"


class PreviewResponse(BaseModel):
    compiled: str
    hash:     str


@router.post("/preview", summary="Compile custom CSS or SCSS (no save)")
async def preview(body: PreviewRequest) -> PreviewResponse:
    # SCSS runs a bounded subprocess; keep it off the event loop.
    out = await asyncio.to_thread(compiled_css, body, body.owner)
    return PreviewResponse(compiled=out.compiled, hash=out.hash)
