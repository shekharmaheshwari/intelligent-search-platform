# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Checkout against a real (throwaway) Postgres: cart scope and legacy carts,
one session per cart version, unknown outcomes, webhooks and cart cleanup.

Runs only when CHECKOUT_TEST_DATABASE_URL points at an empty test database
(it creates the schema there). Products are priced by a fake; the payment
system is a fake adapter.
"""
from __future__ import annotations

import json
import os
import uuid

import pytest

from isp.config import settings
from isp.models.payment_connection import PaymentConnectionIn, PaymentSettings
from isp.services.domain import cart_service, checkout_service, order_service, payment_connection_service
from isp.services.domain import attempt_state as A
from isp.services.domain.cart_service import CartError, Priced
from isp.services.domain.order_totals import ProviderTotals
from isp.services.infra import database, payments
from isp.services.infra.payments.base import DefiniteFailure, OutcomeUnknown, ProviderEvent, SessionOpen

DSN = os.environ.get("CHECKOUT_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not DSN, reason="CHECKOUT_TEST_DATABASE_URL not set")
EXCL = PaymentSettings(tax_mode="provider", shipping_mode="none", stock_policy="allow")


class FakeProvider:
    """Sessions by idempotency key: replaying a key returns the same session, like Stripe."""
    name = "stripe"

    def __init__(self):
        self.sessions: dict[str, str] = {}
        self.calls = 0
        self.plan: list[str] = []          # per call: ok | lost (made, answer lost) | refuse
        self.close_plan: list[str] = []    # per close: expired | complete | unknown
        self.closed: list[str] = []

    async def create_checkout(self, snapshot, conn, key):
        self.calls += 1
        self.last_conn = conn
        step = self.plan.pop(0) if self.plan else "ok"
        if step == "refuse":
            raise DefiniteFailure("bad request")
        sid = self.sessions.setdefault(key, f"cs_{len(self.sessions) + 1}")
        if step == "lost":
            raise OutcomeUnknown("timeout")
        return SessionOpen(session_id=sid, url=f"https://pay.example/{sid}")

    async def close_checkout(self, session_id, conn):
        step = self.close_plan.pop(0) if self.close_plan else "expired"
        if step == "unknown":
            raise OutcomeUnknown("timeout")
        if step == "expired":
            self.closed.append(session_id)
        return step

    def parse_webhook(self, raw, headers, conn):
        d = json.loads(raw)
        t = d.get("totals")
        return ProviderEvent(event_id=d["id"], kind=d["kind"], session_id=d.get("session", ""),
                             payment_ref=d.get("payment", ""), extra=d.get("extra", {}),
                             totals=ProviderTotals(**t) if t else None)

    def check_keys(self, conn, *, for_checkout=True):
        return []


@pytest.fixture
async def world(monkeypatch):
    monkeypatch.setattr(settings, "database_url", DSN)
    database._pool = None
    await database.init_db()
    pool = await database.get_pool()
    tag = uuid.uuid4().hex[:6]
    ids = {"s1": f"s1-{tag}", "s2": f"s2-{tag}", "i1": f"a{tag}", "i2": f"b{tag}", "p1": f"p1-{tag}", "p2": f"p2-{tag}"}
    async with pool.acquire() as conn:
        for s in ("s1", "s2"):
            await conn.execute("INSERT INTO stores (id, name) VALUES ($1, $2)", ids[s], ids[s])
        for i, s in (("i1", "s1"), ("i2", "s2")):
            await conn.execute("INSERT INTO indexes (id, name, created_at, store_id) VALUES ($1, $2, 'now', $3)", ids[i], ids[i], ids[s])
        for p, i in (("p1", "i1"), ("p2", "i2")):
            await conn.execute("INSERT INTO site_pages (id, index_id, slug, config) VALUES ($1, $2, $3, '{}'::jsonb)", ids[p], ids[i], ids[p])
    prices = {"d1": 1000, "d2": 2500}
    currencies: dict[str, str] = {}

    async def fake_price(page_id, index_id, doc_id, quantity=1, strict=False, default_currency=""):
        return Priced(unit_price_cents=prices[doc_id], currency=currencies.get(doc_id, "USD"), title=doc_id, image="", url="")
    monkeypatch.setattr(cart_service, "price_item", fake_price)
    fake = FakeProvider()
    real = payments._ADAPTERS["stripe"]
    payments.register(fake)
    conn_ = await payment_connection_service.create_connection(PaymentConnectionIn(
        store_id=ids["s1"], name="Test", settings=EXCL, secrets={"secret_key": "sk_test_1", "webhook_secret": "whsec_1"}))
    ids["conn"] = conn_.id
    yield {"ids": ids, "fake": fake, "prices": prices, "currencies": currencies, "pool": pool}
    payments.register(real)
    await pool.close()
    database._pool = None


async def _cart(w, *lines):
    cart = await cart_service.create_cart(w["ids"]["p1"])
    for doc, qty in lines:
        cart = await cart_service.add_item(cart.id, w["ids"]["p1"], w["ids"]["i1"], doc, qty)
    return cart


def _event(eid, kind, session, total=None, extra=None):
    body = {"id": eid, "kind": kind, "session": session, "payment": f"pi_{session}", "extra": extra or {}}
    if total is not None:
        body["totals"] = dict(session_id=session, currency="usd", items_amount=total, discount=0, tax=0, shipping=0, total=total)
    return json.dumps(body).encode()


async def _paid(w, session, total, eid="evt_1"):
    return await order_service.handle_webhook(w["ids"]["conn"], _event(eid, "paid", session, total), {})


# ── store scope and legacy carts ─────────────────────────────────────────────

async def test_a_cart_only_takes_items_of_its_store(world):
    w = world
    cart = await _cart(w, ("d1", 1))
    assert cart.store_id == w["ids"]["s1"]
    with pytest.raises(CartError) as e:
        await cart_service.add_item(cart.id, w["ids"]["p2"], w["ids"]["i2"], "d1", 1)
    assert e.value.status == 409


async def test_legacy_mixed_cart_is_split_per_store_on_claim(world):
    w, pool = world, world["pool"]
    async with pool.acquire() as conn:
        legacy = await conn.fetchval("INSERT INTO carts (currency) VALUES ('USD') RETURNING id")
        for idx, doc in (("i1", "d1"), ("i2", "d2")):
            await conn.execute("""INSERT INTO cart_items (cart_id, page_id, index_id, doc_id, quantity, unit_price_cents)
                                  VALUES ($1, 'x', $2, $3, 1, 100)""", legacy, w["ids"][idx], doc)
    claim = await cart_service.claim_cart(legacy, w["ids"]["p1"])
    assert claim.cart.id == legacy and claim.cart.store_id == w["ids"]["s1"]
    assert [l.doc_id for l in claim.cart.items] == ["d1"]
    other = await cart_service.get_cart(claim.carts[w["ids"]["s2"]])
    assert other.store_id == w["ids"]["s2"] and [l.doc_id for l in other.items] == ["d2"]


async def test_single_store_and_empty_legacy_carts_are_bound(world):
    w, pool = world, world["pool"]
    async with pool.acquire() as conn:
        one = await conn.fetchval("INSERT INTO carts DEFAULT VALUES RETURNING id")
        await conn.execute("""INSERT INTO cart_items (cart_id, page_id, index_id, doc_id, quantity, unit_price_cents)
                              VALUES ($1, 'x', $2, 'd1', 1, 100)""", one, w["ids"]["i2"])
        empty = await conn.fetchval("INSERT INTO carts DEFAULT VALUES RETURNING id")
    await database.init_db()          # the migration binds single-store carts
    assert (await cart_service.get_cart(one)).store_id == w["ids"]["s2"]
    assert (await cart_service.claim_cart(empty, w["ids"]["p1"])).cart.store_id == w["ids"]["s1"]


# ── one session per cart version, unknown outcomes ───────────────────────────

async def test_two_requests_with_different_keys_get_one_session(world):
    w = world
    cart = await _cart(w, ("d1", 2))
    a = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    b = await checkout_service.start(cart.id, w["ids"]["p1"], "key-bbbbbbbb")
    assert a.status == b.status == "open" and a.attempt_id == b.attempt_id and a.url == b.url
    assert len(w["fake"].sessions) == 1


async def test_timeout_after_the_session_was_made_is_reconciled_without_a_second_session(world):
    w = world
    w["fake"].plan = ["lost"]
    cart = await _cart(w, ("d1", 1))
    first = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    assert first.status == "pending" and first.url == ""
    again = await checkout_service.start(cart.id, w["ids"]["p1"], "key-cccccccc")   # a new click: same attempt
    assert again.attempt_id == first.attempt_id and again.status == "open"
    assert len(w["fake"].sessions) == 1 and w["fake"].calls == 2


async def test_definite_refusal_fails_and_allows_a_new_attempt(world):
    w = world
    w["fake"].plan = ["refuse"]
    cart = await _cart(w, ("d1", 1))
    first = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    assert first.status == "failed"
    second = await checkout_service.start(cart.id, w["ids"]["p1"], "key-bbbbbbbb")
    assert second.status == "open" and second.attempt_id != first.attempt_id


async def test_changed_price_is_used_and_written_to_the_cart(world):
    w = world
    cart = await _cart(w, ("d1", 1))
    w["prices"]["d1"] = 1200
    reply = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    status = await checkout_service.order_status(reply.attempt_id)
    assert status.total_minor == 1200
    assert (await cart_service.get_cart(cart.id)).items[0].unit_price_cents == 1200


async def test_mixed_currencies_are_refused_even_when_the_cart_has_none(world):
    w = world
    cart = await _cart(w, ("d1", 1), ("d2", 1))
    async with w["pool"].acquire() as conn:
        await conn.execute("UPDATE carts SET currency = '' WHERE id = $1", cart.id)
    w["currencies"]["d1"] = "JPY"                  # repriced: 1000 JPY + 2500 USD
    with pytest.raises(checkout_service.CheckoutError, match="mixes currencies"):
        await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    async with w["pool"].acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM orders WHERE cart_id = $1", cart.id) == 0


def test_order_currency_is_resolved_once_and_every_line_must_match():
    oc = checkout_service._order_currency
    assert oc("", ["jpy", "JPY"]) == "JPY"
    assert oc("USD", ["USD", "usd"]) == "USD"
    assert oc("", ["", ""]) == ""                    # nothing known: refused later as "no known currency"
    for cart, lines in (("", ["JPY", "USD"]), ("USD", ["JPY"])):
        with pytest.raises(checkout_service.CheckoutError, match="mixes currencies"):
            oc(cart, lines)
    for cart, lines in (("JPY", ["JPY", ""]), ("", ["JPY", ""])):
        with pytest.raises(checkout_service.CheckoutError, match="no currency"):
            oc(cart, lines)                          # a line without one is never skipped


async def test_item_without_currency_is_priced_in_the_carts_currency(world, monkeypatch):
    """A JPY cart with 100 JPY and a currencyless "100" must be 200 JPY, not 10,100."""
    w = world
    seen = []

    async def price(page_id, index_id, doc_id, quantity=1, strict=False, default_currency=""):
        seen.append((doc_id, default_currency))
        own = "JPY" if doc_id == "d1" else ""
        cur = (own or default_currency).upper()
        minor = 100 if cur == "JPY" else 10000                 # what to_minor does with "100"
        return Priced(unit_price_cents=minor, currency=cur, title=doc_id, image="", url="")
    cart = await _cart(w, ("d1", 1), ("d2", 1))
    async with w["pool"].acquire() as conn:
        await conn.execute("UPDATE carts SET currency = 'JPY' WHERE id = $1", cart.id)
    monkeypatch.setattr(cart_service, "price_item", price)
    reply = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    status = await checkout_service.order_status(reply.attempt_id)
    assert (status.currency, status.total_minor) == ("JPY", 200)
    assert ("d2", "JPY") in seen                               # the fallback reached pricing


async def test_other_store_or_empty_cart_cant_check_out(world):
    w = world
    cart = await _cart(w)
    with pytest.raises(checkout_service.CheckoutError):
        await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    with pytest.raises(checkout_service.CheckoutError):
        await checkout_service.start(cart.id, w["ids"]["p2"], "key-aaaaaaaa")


# ── webhooks, late payments, cleanup ─────────────────────────────────────────

async def test_paid_event_completes_and_cleans_up_exactly_once(world):
    w = world
    cart = await _cart(w, ("d1", 2))
    reply = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    sid = w["fake"].sessions[next(iter(w["fake"].sessions))]
    assert await _paid(w, sid, 2000) == "paid"
    assert await _paid(w, sid, 2000) == "duplicate"
    assert await _paid(w, sid, 2000, eid="evt_2") == "paid"          # another event id, already paid
    assert (await cart_service.get_cart(cart.id)).items == []
    status = await checkout_service.order_status(reply.attempt_id)
    assert status.status == "paid"


async def test_readded_product_and_extra_quantity_survive_the_payment(world):
    w = world
    cart = await _cart(w, ("d1", 2), ("d2", 1))
    await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    sid = next(iter(w["fake"].sessions.values()))
    # While paying: d1 removed and added again (new line), d2 raised to 3 (same line).
    await cart_service.remove_item(cart.id, w["ids"]["i1"], "d1")
    await cart_service.add_item(cart.id, w["ids"]["p1"], w["ids"]["i1"], "d1", 1)
    await cart_service.set_quantity(cart.id, w["ids"]["i1"], "d2", 3)
    await _paid(w, sid, 4500)
    left = {l.doc_id: l.quantity for l in (await cart_service.get_cart(cart.id)).items}
    assert left == {"d1": 1, "d2": 2}


async def test_payment_after_the_attempt_was_abandoned_is_recorded_as_late(world):
    w = world
    cart = await _cart(w, ("d1", 1))
    reply = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    async with w["pool"].acquire() as conn:
        await conn.execute("UPDATE checkout_attempts SET status = $2 WHERE id = $1", reply.attempt_id, A.ABANDONED)
    await _paid(w, next(iter(w["fake"].sessions.values())), 1000)
    async with w["pool"].acquire() as conn:
        o = await conn.fetchrow("SELECT o.payment_status, o.late_payment, a.status FROM orders o JOIN checkout_attempts a ON a.order_id = o.id WHERE a.id = $1", reply.attempt_id)
    assert (o["payment_status"], o["late_payment"], o["status"]) == ("paid", True, A.COMPLETED)


async def test_event_for_an_unknown_attempt_is_matched_by_its_ids(world):
    w = world
    w["fake"].plan = ["lost"]
    cart = await _cart(w, ("d1", 1))
    reply = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    async with w["pool"].acquire() as conn:
        order_id = await conn.fetchval("SELECT order_id FROM checkout_attempts WHERE id = $1", reply.attempt_id)
    raw = _event("evt_9", "paid", "cs_1", 1000, extra={"attempt_id": reply.attempt_id, "order_id": order_id})
    assert await order_service.handle_webhook(w["ids"]["conn"], raw, {}) == "paid"
    assert (await checkout_service.order_status(reply.attempt_id)).status == "paid"


async def test_wrong_totals_are_recorded_but_need_review(world):
    w = world
    cart = await _cart(w, ("d1", 1))
    reply = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    sid = next(iter(w["fake"].sessions.values()))
    await order_service.handle_webhook(w["ids"]["conn"], _event("evt_1", "paid", sid, 900), {})
    order = (await order_service.list_orders(w["ids"]["s1"]))[0]
    assert order.payment_status == "paid" and order.needs_review and "items amount" in order.review_reason
    assert (await checkout_service.order_status(reply.attempt_id)).status == "paid"


async def test_reading_the_order_changes_nothing(world):
    w = world
    cart = await _cart(w, ("d1", 1))
    reply = await checkout_service.start(cart.id, w["ids"]["p1"], "key-aaaaaaaa")
    for _ in range(3):
        assert (await checkout_service.order_status(reply.attempt_id)).status == "none"
    assert len((await cart_service.get_cart(cart.id)).items) == 1


async def test_cart_id_echoed_back_must_match_the_order(world):
    w = world
    cart = await _cart(w, ("d1", 1))
    await checkout_service.start(cart.id, w["ids"]["p1"], "key-cartecho1")
    sid = w["fake"].sessions[next(iter(w["fake"].sessions))]
    raw = _event("evt_c1", "paid", sid, 1000, extra={"cart_id": "some-other-cart"})
    assert await order_service.handle_webhook(w["ids"]["conn"], raw, {}) == "paid"
    async with w["pool"].acquire() as conn:
        order = await conn.fetchrow("SELECT * FROM orders WHERE cart_id = $1", cart.id)
    assert order["needs_review"] and "some-other-cart" in order["review_reason"]
    assert order["cart_cleaned_at"] is None                         # the cart is left alone
    assert len((await cart_service.get_cart(cart.id)).items) == 1
    assert (await order_service.get_order(order["id"])).cart_id == cart.id


# ── review fixes ─────────────────────────────────────────────────────────────

async def test_retry_uses_the_frozen_rules_not_the_changed_settings(world):
    from isp.models.payment_connection import PaymentConnectionPatch
    w = world
    cart = await _cart(w, ("d1", 1))
    w["fake"].plan = ["lost"]
    first = await checkout_service.start(cart.id, w["ids"]["p1"], "key-frozen01")
    assert first.status == "pending"
    changed = EXCL.model_copy(update={"shipping_mode": "fixed", "fixed_shipping": 900, "shipping_countries": ["US"]})
    await payment_connection_service.update_connection(w["ids"]["conn"], PaymentConnectionPatch(settings=changed))
    again = await checkout_service.attempt_reply(first.attempt_id)
    assert again.status == "open"
    assert w["fake"].last_conn.config.shipping_mode == "none"        # what the order was made with
    assert w["fake"].last_conn.config == EXCL.to_provider_config()   # the whole provider config, not the edited one
    assert len(w["fake"].sessions) == 1


async def test_changed_keys_stop_the_retry_and_flag_the_order(world):
    from isp.models.payment_connection import PaymentConnectionPatch, PaymentSecretsIn
    w = world
    cart = await _cart(w, ("d1", 1))
    w["fake"].plan = ["lost"]
    first = await checkout_service.start(cart.id, w["ids"]["p1"], "key-account1")
    calls = w["fake"].calls
    await payment_connection_service.update_connection(
        w["ids"]["conn"], PaymentConnectionPatch(secrets=PaymentSecretsIn(secret_key="sk_test_other")))
    again = await checkout_service.attempt_reply(first.attempt_id)
    assert again.status == "pending" and w["fake"].calls == calls     # nothing sent with the new keys
    async with w["pool"].acquire() as conn:
        order = await conn.fetchrow("SELECT * FROM orders WHERE cart_id = $1", cart.id)
    assert order["needs_review"] and "keys changed" in order["review_reason"]


async def test_refund_that_arrives_before_the_payment_is_kept_and_applied(world):
    w = world
    cart = await _cart(w, ("d1", 1))
    await checkout_service.start(cart.id, w["ids"]["p1"], "key-refund01")
    sid = w["fake"].sessions[next(iter(w["fake"].sessions))]
    refund = json.dumps({"id": "evt_r1", "kind": "refunded", "payment": f"pi_{sid}"}).encode()
    assert await order_service.handle_webhook(w["ids"]["conn"], refund, {}) == "pending"
    assert await order_service.handle_webhook(w["ids"]["conn"], refund, {}) == "duplicate"   # redelivery: still kept once
    assert await _paid(w, sid, 1000, eid="evt_p1") == "paid"
    async with w["pool"].acquire() as conn:
        order = await conn.fetchrow("SELECT * FROM orders WHERE cart_id = $1", cart.id)
        left = await conn.fetchval("SELECT count(*) FROM payment_events WHERE connection_id = $1 AND NOT applied",
                                   w["ids"]["conn"])
    assert order["payment_status"] == "refunded" and left == 0


async def test_line_from_an_index_moved_to_another_store_cant_be_charged(world):
    w = world
    cart = await _cart(w, ("d1", 1))                         # added on page p1 (index i1, store s1)
    tag = uuid.uuid4().hex[:6]
    async with w["pool"].acquire() as conn:                  # a second page of store s1 to check out from
        await conn.execute("INSERT INTO indexes (id, name, created_at, store_id) VALUES ($1, $1, 'now', $2)", f"c{tag}", w["ids"]["s1"])
        await conn.execute("INSERT INTO site_pages (id, index_id, slug, config) VALUES ($1, $2, $1, '{}'::jsonb)", f"p3-{tag}", f"c{tag}")
        await conn.execute("UPDATE indexes SET store_id = $2 WHERE id = $1", w["ids"]["i1"], w["ids"]["s2"])
    with pytest.raises(checkout_service.CheckoutError) as e:
        await checkout_service.start(cart.id, f"p3-{tag}", "key-moved001")
    assert e.value.status == 409 and "no longer sold by this store" in e.value.detail
    assert w["fake"].calls == 0


async def test_cart_edited_while_commerce_was_off_is_priced_again(world, monkeypatch):
    """on → checkout → off → edit → on: the old attempt isn't reused for the changed cart."""
    from isp.services.infra import commerce_schema
    w = world
    cart = await _cart(w, ("d1", 1))
    first = await checkout_service.start(cart.id, w["ids"]["p1"], "key-before-off")
    assert first.status == "open"
    version = (await cart_service.get_cart(cart.id)).version
    monkeypatch.setattr(settings, "commerce_enabled", False)
    edited = await cart_service.add_item(cart.id, w["ids"]["p1"], w["ids"]["i1"], "d2", 1)
    assert edited.version == version                     # off never writes store columns
    monkeypatch.setattr(settings, "commerce_enabled", True)
    async with w["pool"].acquire() as conn:
        assert await commerce_schema.retire_stale_versions(conn) >= 1
    again = await checkout_service.start(cart.id, w["ids"]["p1"], "key-after-on")
    assert again.status == "open" and again.attempt_id != first.attempt_id
    async with w["pool"].acquire() as conn:
        total = await conn.fetchval(
            "SELECT o.items_amount FROM checkout_attempts a JOIN orders o ON o.id = a.order_id WHERE a.id = $1",
            again.attempt_id)
    assert total == 1000 + 2500


async def _toggle_and_edit(w, monkeypatch, cart_id):
    """commerce off → add an item → commerce on (with the start-up step)."""
    from isp.services.infra import commerce_schema
    monkeypatch.setattr(settings, "commerce_enabled", False)
    await cart_service.add_item(cart_id, w["ids"]["p1"], w["ids"]["i1"], "d2", 1)
    monkeypatch.setattr(settings, "commerce_enabled", True)
    async with w["pool"].acquire() as conn:
        await commerce_schema.retire_stale_versions(conn)


async def _attempt(w, attempt_id):
    async with w["pool"].acquire() as conn:
        return await conn.fetchrow(
            "SELECT a.status, a.cart_version, o.items_amount FROM checkout_attempts a JOIN orders o ON o.id = a.order_id "
            "WHERE a.id = $1", attempt_id)


async def test_retry_with_the_original_key_after_the_cart_changed_gets_a_new_page(world, monkeypatch):
    """The browser keeps its key after a lost answer: the old page is abandoned, never redirected to."""
    w = world
    cart = await _cart(w, ("d1", 1))
    first = await checkout_service.start(cart.id, w["ids"]["p1"], "key-original")
    await _toggle_and_edit(w, monkeypatch, cart.id)
    again = await checkout_service.start(cart.id, w["ids"]["p1"], "key-original")
    assert again.status == "open" and again.attempt_id != first.attempt_id and again.url != first.url
    old, new = await _attempt(w, first.attempt_id), await _attempt(w, again.attempt_id)
    assert old["status"] == A.EXPIRED and new["items_amount"] == 1000 + 2500
    assert w["fake"].closed == [first.url.rsplit("/", 1)[1]]          # expired at the provider first
    assert new["cart_version"] == (await cart_service.get_cart(cart.id)).version


async def test_unresolved_old_attempt_blocks_a_second_page_until_reconciled(world, monkeypatch):
    w = world
    cart = await _cart(w, ("d1", 1))
    w["fake"].plan = ["lost", "lost"]                 # first try and its reconcile both lose the answer
    first = await checkout_service.start(cart.id, w["ids"]["p1"], "key-original")
    assert first.status == "pending"
    await _toggle_and_edit(w, monkeypatch, cart.id)
    with pytest.raises(checkout_service.CheckoutError) as e:
        await checkout_service.start(cart.id, w["ids"]["p1"], "key-original")
    assert e.value.status == 409 and len(w["fake"].sessions) == 1    # no second payment page
    again = await checkout_service.start(cart.id, w["ids"]["p1"], "key-original")  # reconcile now answers
    assert again.status == "open" and again.attempt_id != first.attempt_id
    assert (await _attempt(w, first.attempt_id))["status"] == A.EXPIRED


@pytest.mark.parametrize("outcome", ["unknown", "complete"])
async def test_old_page_not_confirmed_closed_blocks_a_new_one(world, monkeypatch, outcome):
    """The old page may still be payable (unknown) or was paid (complete): no second page."""
    w = world
    cart = await _cart(w, ("d1", 1))
    first = await checkout_service.start(cart.id, w["ids"]["p1"], "key-original")
    await _toggle_and_edit(w, monkeypatch, cart.id)
    w["fake"].close_plan = [outcome]
    with pytest.raises(checkout_service.CheckoutError) as e:
        await checkout_service.start(cart.id, w["ids"]["p1"], "key-new")
    assert e.value.status == 409 and len(w["fake"].sessions) == 1
    assert (await _attempt(w, first.attempt_id))["status"] == A.OPEN
    if outcome == "unknown":                          # once the provider confirms, checkout goes on
        again = await checkout_service.start(cart.id, w["ids"]["p1"], "key-new")
        assert again.status == "open" and (await _attempt(w, first.attempt_id))["status"] == A.EXPIRED
