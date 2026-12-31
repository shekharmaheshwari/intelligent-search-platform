# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""/v1/orders — checkout orders per store (admin): pending, failed, paid, needing review."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from isp.models.checkout import Order
from isp.models.order_search import OrderFilters, OrderPage
from isp.services.domain import order_search, order_service

router = APIRouter(prefix="/orders", tags=["payments"])


@router.get("", summary="List orders")
async def list_orders(store_id: str | None = Query(None, max_length=64),
                      limit: int = Query(100, ge=1, le=500)) -> list[Order]:
    return await order_service.list_orders(store_id, limit)


@router.get("/search", summary="Search orders: text, status, store, dates, sort, paging")
async def search_orders(filters: Annotated[OrderFilters, Query()]) -> OrderPage:
    return await order_search.search_orders(filters)


@router.get("/{order_id}", summary="Get an order with its lines")
async def get_order(order_id: str) -> Order:
    order = await order_service.get_order(order_id)
    if order is None:
        raise HTTPException(404, "Order not found")
    return order
