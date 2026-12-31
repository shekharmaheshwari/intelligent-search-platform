# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Checkout routes are open to shoppers and webhooks; payments admin needs a login."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from isp.auth.middleware import AuthMiddleware
from isp.models.checkout import AttemptReply, OrderStatus
from isp.routers import checkout as checkout_router
from isp.routers import orders as orders_router
from isp.routers import payment_connections as pc_router
from isp.services.domain.order_service import WebhookError

CID = "6f1c2a52-5d1e-4c39-9f43-3f1f7a0f9a10"


def _client(monkeypatch, start_reply):
    calls = []
    svc = checkout_router.checkout

    async def start(cart_id, page_id, key):
        calls.append(("start", cart_id, page_id, key)); return start_reply
    async def attempt(aid): return AttemptReply(status="open", attempt_id=aid, url="https://pay/x")
    async def order(aid): return OrderStatus(order_id="ORD-1", status="paid", total_minor=100, currency="USD")
    async def available(pid): return pid == "p1"
    async def webhook(cid, raw, headers):
        if cid == "bad":
            raise WebhookError(400, "Stripe-Signature doesn't match")
        calls.append(("hook", cid, raw)); return "paid"
    for name, fn in {"start": start, "attempt_reply": attempt, "order_status": order, "available": available}.items():
        monkeypatch.setattr(svc, name, fn)
    monkeypatch.setattr(checkout_router.order_service, "handle_webhook", webhook)
    app = FastAPI()
    app.add_middleware(AuthMiddleware)
    for r in (checkout_router.router, orders_router.router, pc_router.router):
        app.include_router(r, prefix="/v1")
    return TestClient(app), calls


def test_shopper_routes_need_no_login(monkeypatch):
    client, calls = _client(monkeypatch, AttemptReply(status="open", attempt_id="a1", url="https://pay/x"))
    r = client.post(f"/v1/carts/{CID}/checkout", json={"page_id": "p1", "idempotency_key": "key-12345"})
    assert r.status_code == 200 and r.json()["url"] == "https://pay/x"
    assert client.get("/v1/checkout/attempts/a1").json()["status"] == "open"
    assert client.get("/v1/checkout/attempts/a1/order").json()["status"] == "paid"
    assert client.get("/v1/checkout/available", params={"page_id": "p1"}).json() == {"ready": True}
    assert calls == [("start", CID, "p1", "key-12345")]


def test_pending_is_202(monkeypatch):
    client, _ = _client(monkeypatch, AttemptReply(status="pending", attempt_id="a1"))
    r = client.post(f"/v1/carts/{CID}/checkout", json={"page_id": "p1", "idempotency_key": "key-12345"})
    assert r.status_code == 202 and r.json()["url"] == ""


def test_webhooks_pass_the_raw_body_and_bad_ones_are_400(monkeypatch):
    client, calls = _client(monkeypatch, None)
    assert client.post("/v1/payments/webhook/c1", content=b'{"x": 1}').json()["outcome"] == "paid"
    assert calls[-1] == ("hook", "c1", b'{"x": 1}')
    assert client.post("/v1/payments/webhook/bad", content=b"{}").status_code == 400


def test_payments_admin_needs_login(monkeypatch):
    client, _ = _client(monkeypatch, None)
    assert client.get("/v1/payment-connections").status_code == 401
    assert client.get("/v1/orders").status_code == 401
    assert client.get("/v1/checkout/attempts").status_code == 401


def test_order_search_route_needs_login_and_reads_filters(monkeypatch):
    from isp.models.order_search import OrderPage
    seen = []

    async def search(f):
        seen.append(f); return OrderPage(items=[], total=0, offset=f.offset, limit=f.limit)
    monkeypatch.setattr(orders_router.order_search, "search_orders", search)
    client, _ = _client(monkeypatch, None)
    assert client.get("/v1/orders/search").status_code == 401
    app = FastAPI(); app.include_router(orders_router.router, prefix="/v1")   # past the login check
    r = TestClient(app).get("/v1/orders/search", params={"q": "pi_1", "status": "paid", "since": "2026-01-01",
                                                          "sort": "total_high", "offset": 50, "limit": 50})
    assert r.status_code == 200 and r.json()["total"] == 0
    f = seen[0]
    assert (f.q, f.status, str(f.since), f.sort, f.offset) == ("pi_1", "paid", "2026-01-01", "total_high", 50)
    assert TestClient(app).get("/v1/orders/search", params={"status": "bogus"}).status_code == 422
