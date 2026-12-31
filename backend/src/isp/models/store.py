# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Stores: the merchant an index, its pages, carts and payments belong to."""
from __future__ import annotations

from pydantic import BaseModel, Field


class StoreIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class Store(BaseModel):
    id:          str
    name:        str
    index_ids:   list[str] = Field(default_factory=list)
    created_at:  str = ""


class IndexStoreIn(BaseModel):
    store_id: str = Field(min_length=1, max_length=64)
