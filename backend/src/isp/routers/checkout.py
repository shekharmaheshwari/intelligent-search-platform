# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Checkout for shoppers (no ISP login) and payment webhooks.

  POST /v1/carts/{id}/checkout              start: 200 open {url} | 202 pending | 200 failed
  GET  /v1/checkout/attempts/{id}           ask again while pending
  GET  /v1/checkout/attempts/{id}/order     the order's status, for the return page (read only)
  GET  /v1/checkout/available?page_id=      whether the page's store can take payments
  POST /v1/payments/webhook/{connection_id} provider events (verified on the raw body)

Return pages never change an order; only verified webhooks do.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request, Response

from isp.models.checkout import AttemptReply, CheckoutAvailable, CheckoutIn, OrderStatus
from isp.services.domain import checkout_service as checkout
from isp.services.domain import order_service
from isp.services.domain.checkout_service import CheckoutError
from isp.services.domain.order_service import WebhookError

router = APIRouter(tags=["checkout"])
MAX_WEBHOOK_BYTES = 512 * 1024


def _answer(reply: AttemptReply, response: Response) -> AttemptReply:
    if reply.status == "pending":
        response.status_code = 202
    return reply


async def _run(coro):
    try:
        return await coro
    except CheckoutError as e:
        raise HTTPException(e.status, e.detail) from None


@router.post("/carts/{cart_id}/checkout", summary="Start checkout for a cart")
async def start_checkout(cart_id: str, body: CheckoutIn, response: Response) -> AttemptReply:
    return _answer(await _run(checkout.start(cart_id, body.page_id, body.idempotency_key)), response)


@router.get("/checkout/attempts/{attempt_id}", summary="A checkout attempt's status")
async def get_attempt(attempt_id: str, response: Response) -> AttemptReply:
    return _answer(await _run(checkout.attempt_reply(attempt_id)), response)


@router.get("/checkout/attempts/{attempt_id}/order", summary="The order's status (read only)")
async def get_attempt_order(attempt_id: str) -> OrderStatus:
    return await _run(checkout.order_status(attempt_id))


@router.get("/checkout/available", summary="Whether a page's store can take payments")
async def checkout_available(page_id: str = Query(..., min_length=1, max_length=64)) -> CheckoutAvailable:
    return CheckoutAvailable(ready=await checkout.available(page_id))


@router.post("/payments/webhook/{connection_id}", summary="Payment provider webhook")
async def payment_webhook(connection_id: str, request: Request) -> dict:
    raw = await request.body()
    if len(raw) > MAX_WEBHOOK_BYTES:
        raise HTTPException(413, "Webhook too large")
    try:
        outcome = await order_service.handle_webhook(connection_id, raw, dict(request.headers))
    except WebhookError as e:
        raise HTTPException(e.status, e.detail) from None
    return {"received": True, "outcome": outcome}
