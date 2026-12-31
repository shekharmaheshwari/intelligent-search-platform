# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""/v1/features — which optional features this server has on. Public; every UI asks here."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from isp.config import settings

router = APIRouter(tags=["features"])


class Features(BaseModel):
    commerce: bool      # checkout, payments, stores and orders


@router.get("/features", summary="Optional features this server has on")
async def features() -> Features:
    return Features(commerce=settings.commerce_enabled)
