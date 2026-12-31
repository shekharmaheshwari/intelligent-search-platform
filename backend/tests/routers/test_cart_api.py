# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""/v1/carts is open to shoppers (no ISP login) and maps cart errors to HTTP statuses."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from isp.auth.middleware import AuthMiddleware
from isp.models.cart import Cart, CartClaim
from isp.routers import cart as cart_router
from isp.services.domain.cart_service import CartError

CID = "6f1c2a52-5d1e-4c39-9f43-3f1f7a0f9a10"


def _client(monkeypatch):
    calls: list = []

    async def create(page_id=None):
        calls.append(("create", page_id)); return Cart(id=CID, store_id="s1" if page_id else "")
    async def get(cid):
        if cid != CID:
            raise CartError(404, "Cart not found")
        return Cart(id=cid)
    async def add(cid, page_id, index_id, doc_id, qty):
        calls.append(("add", page_id, index_id, doc_id, qty))
        return Cart(id=cid, item_count=qty, subtotal_cents=500 * qty)
    async def setq(cid, index_id, doc_id, qty):
        calls.append(("set", index_id, doc_id, qty)); return Cart(id=cid)
    async def remove(cid, index_id, doc_id):
        calls.append(("remove", index_id, doc_id)); return Cart(id=cid)
    async def claim(cid, page_id):
        calls.append(("claim", cid, page_id))
        return CartClaim(cart=Cart(id=cid, store_id="s1"), carts={"s1": cid, "s2": "other"})

    svc = cart_router.carts
    for name, fn in {"create_cart": create, "get_cart": get, "add_item": add,
                     "set_quantity": setq, "remove_item": remove, "claim_cart": claim}.items():
        monkeypatch.setattr(svc, name, fn)
    app = FastAPI()
    app.add_middleware(AuthMiddleware)
    app.include_router(cart_router.router, prefix="/v1")
    return TestClient(app), calls


def test_cart_routes_need_no_login(monkeypatch):
    client, calls = _client(monkeypatch)
    assert client.post("/v1/carts").json()["id"] == CID
    assert client.get(f"/v1/carts/{CID}").status_code == 200
    r = client.post(f"/v1/carts/{CID}/items", json={"page_id": "p", "index_id": "i", "doc_id": "d", "quantity": 2})
    assert r.status_code == 200 and r.json()["subtotal_cents"] == 1000
    assert client.patch(f"/v1/carts/{CID}/items", json={"index_id": "i", "doc_id": "d", "quantity": 0}).status_code == 200
    assert client.delete(f"/v1/carts/{CID}/items", params={"index_id": "i", "doc_id": "d"}).status_code == 200
    assert calls == [("create", None), ("add", "p", "i", "d", 2), ("set", "i", "d", 0), ("remove", "i", "d")]


def test_carts_are_made_for_a_page_and_claimed_without_login(monkeypatch):
    client, calls = _client(monkeypatch)
    assert client.post("/v1/carts", json={"page_id": "p"}).json()["store_id"] == "s1"
    r = client.post(f"/v1/carts/{CID}/claim", json={"page_id": "p"})
    assert r.status_code == 200 and r.json()["carts"] == {"s1": CID, "s2": "other"}
    assert calls == [("create", "p"), ("claim", CID, "p")]


def test_price_is_not_accepted_and_bad_quantities_are_refused(monkeypatch):
    client, calls = _client(monkeypatch)
    body = {"page_id": "p", "index_id": "i", "doc_id": "d", "quantity": 1, "unit_price_cents": 1}
    client.post(f"/v1/carts/{CID}/items", json=body)
    assert calls == [("add", "p", "i", "d", 1)]          # the price in the body is ignored
    for q in (0, 100):
        assert client.post(f"/v1/carts/{CID}/items", json={**body, "quantity": q}).status_code == 422


def test_cart_errors_become_http_statuses(monkeypatch):
    client, _ = _client(monkeypatch)
    assert client.get("/v1/carts/nope").status_code == 404


def test_other_v1_routes_still_need_login(monkeypatch):
    client, _ = _client(monkeypatch)
    assert client.get("/v1/carts-admin").status_code == 401
