# checkout-adapters

Provider-neutral hosted checkout for Python applications. Stripe is the first provider.

The library does four things:

- **Opens a hosted payment page** from an order snapshot. The same snapshot and idempotency key always produce the same request, so retrying after a timeout never creates a second payable page.
- **Closes a payment page** and reports how it ended (`expired` or `complete`).
- **Verifies webhooks** on the raw body and checks that the event's test or live mode matches the connection.
- **Returns one common result**, `ProviderEvent`: `paid`, `authorized`, `failed`, `expired`, `refunded`, `partially_refunded` or `ignored`, with the charged totals where the provider reports them.

Provider errors fall into two classes:

- **`DefiniteFailure`:** the provider refused the request, so no session exists.
- **`OutcomeUnknown`:** timeout, network error or 5xx. A session may exist, so retry with the same key.

## What it does not do

The library stores nothing. Your application owns:

- carts, orders and its database
- where provider keys are kept (the library receives them in a `Connection`)
- business rules such as stock handling, default currency, discounts or review
- when to retry or reconcile
- checking reported totals against your order

## Install

```bash
pip install checkout-adapters
```

It needs Python 3.12+. Its only dependency is `httpx`.

## Quick start

```python
from checkout_adapters import Connection, ProviderConfig, Snapshot, SnapshotLine, adapter

conn = Connection(
    id="shop-1", mode="test",
    config=ProviderConfig(tax_mode="none", shipping_mode="fixed", fixed_shipping=500, shipping_countries=("US",)),
    secret_key=load_secret("stripe_secret_key"),        # from your own secret store
    webhook_secret=load_secret("stripe_webhook_secret"),
)
snapshot = Snapshot(order_id="ORD-1", attempt_id="ORD-1-a1", currency="USD",
                    lines=[SnapshotLine("Mug", 2, 1250)],
                    success_url="https://shop.example/paid", cancel_url="https://shop.example/cart")

stripe = adapter("stripe")
page = await stripe.create_checkout(snapshot, conn, idempotency_key="ORD-1-a1")   # redirect the shopper to page.url

# In your webhook route, pass the raw body and lower-cased headers:
event = stripe.parse_webhook(raw_body, headers, conn)   # raises InvalidEvent if it isn't genuine
if event.kind == "paid":
    ...
```

`ProviderConfig` is frozen and stores sequences as tuples. If you keep it with an order, every retry sends the same request, even if the store's settings change later.

[`examples/standalone_app/app.py`](examples/standalone_app/app.py) is a complete offline run: it uses a mocked Stripe API and a locally signed webhook.

## Tests

```bash
uv run --with pytest --with pytest-asyncio pytest -q          # offline: mocked HTTP and signed fixtures
STRIPE_TEST_SECRET_KEY=sk_test_... uv run --with pytest --with pytest-asyncio pytest -q -m live
```

Live tests are excluded by default. They run only when you select them with `-m live` and set a Stripe test-mode key. Every page they open is expired before the test ends.

## Status

Pre-1.0. The adapter interface may change in minor releases until it has been tried with more than one provider. 1.0 will follow once the public API and its behaviour are stable and documented.

Apache-2.0.
