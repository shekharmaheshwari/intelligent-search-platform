# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
/v1/payment-connections — a store's payment systems (admin). Keys are
write-only: responses only say whether each is saved.

  GET    /v1/payment-connections?store_id=
  POST   /v1/payment-connections
  PATCH  /v1/payment-connections/{id}
  DELETE /v1/payment-connections/{id}      turns it off (kept for its orders)
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from isp.models.payment_connection import PaymentConnection, PaymentConnectionIn, PaymentConnectionPatch
from isp.services.domain import payment_connection_service as svc
from isp.services.domain.payment_connection_service import ConnectionError_

router = APIRouter(prefix="/payment-connections", tags=["payments"])


async def _run(coro):
    try:
        return await coro
    except ConnectionError_ as e:
        raise HTTPException(e.status, e.detail) from None


@router.get("", summary="List payment connections")
async def list_connections(store_id: str | None = Query(None, max_length=64)) -> list[PaymentConnection]:
    return await svc.list_connections(store_id)


@router.post("", status_code=201, summary="Add a payment connection")
async def create_connection(body: PaymentConnectionIn) -> PaymentConnection:
    return await _run(svc.create_connection(body))


@router.patch("/{connection_id}", summary="Change a payment connection")
async def update_connection(connection_id: str, body: PaymentConnectionPatch) -> PaymentConnection:
    return await _run(svc.update_connection(connection_id, body))


@router.delete("/{connection_id}", status_code=204, summary="Turn a payment connection off")
async def delete_connection(connection_id: str) -> None:
    await _run(svc.delete_connection(connection_id))
