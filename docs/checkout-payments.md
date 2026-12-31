# Cart page, checkout and payments

ISP pages can sell: shoppers add products to a cart, review it on a cart page
you design like the PDP, and pay on the store's payment system (Stripe first,
other providers plug in behind the same contract).

## Turning commerce on

Commerce is **on by default**. To turn it off, set `COMMERCE_ENABLED=false`
in `backend/.env` and restart isp-api (you can also stop the Orders app:
`docker compose stop orders`).

| | Off (`COMMERCE_ENABLED=false`) | On (default) |
|---|---|---|
| Checkout, stores, payment connections, orders APIs | not served (404) | served |
| Background reconcile of unknown checkouts | not started | runs every 60 s |
| `GET /v1/features` (public) | `{"commerce": false}` | `{"commerce": true}` |
| Console | no Payments or Orders | Payments page, Orders ↗ |
| Site Builder | no Cart page option or checkout settings | both |
| Published cart page | lines work; no Checkout button, "Checkout isn't available right now" | Checkout button |
| Return pages (`/checkout/success`, `/checkout/cancel`) | "Payment status is temporarily unavailable … please don't pay again" | live order status |
| Orders app | "Commerce is turned off" | orders |
| Carts (add, change, remove, claim), search, PDP, pages | work, with no store | work, one store per cart |
| Pipelines with indexes from different stores | allowed | refused |
| Commerce tables and columns (stores, orders, `store_id`, `line_id`, `version`) | not created, never read or written | created on start |

**ISP decides.** Every UI asks `GET /v1/features` and treats loading, errors
and timeouts as off. Published Site Builder routes ask on the server before
rendering, so the first response is already right. The console build can only
hide more: `PUBLIC_COMMERCE_ENABLED=false` hides commerce whatever ISP says.

**Fully separate.** Off, nothing commerce runs: no routes, no job, no schema,
and carts take the plain path (`cart_scope.PlainScope`; on, `cart_store_scope.StoreScope`).
Turning it on later creates and migrates everything on the next start; turning
it off again leaves what exists in place, unused. Checkout re-checks every
line's store before charging, so carts changed while off can't be charged to
the wrong store. Re-save a pipeline changed while off if it should sell.

**Database.** `init_db` runs the whole schema under one Postgres advisory lock
(instances starting together take turns). With commerce on, the steps that
touch existing rows run in batches that resume after an interruption: foreign keys are added `NOT VALID` and validated separately,
`cart_items.line_id` is filled in batches (not by a default that would rewrite
the table), `NOT NULL` is proven by a validated check first, and the unique
index is built `CONCURRENTLY` (an invalid one left by an interruption is
rebuilt). See `services/infra/store_migration.py`. With 1M cart lines the old
one-shot migration held exclusive locks on carts for 24.5 s; the new one takes
37 s in total but in ~0.1 s batches, with carts usable in between.

## Stores

Every index belongs to a **store** (existing data is in the `default` store).
A page takes the store of its index or pipeline, a pipeline's sources must share
one store, and a cart is bound to one store. Payment connections, orders and
carts never mix stores.

Assign indexes in **Payments → Indexes** (console sidebar), or via
`PUT /v1/stores/indexes/{index_id}`.

Shoppers keep one cart per store in the browser (`isp-cart-id:<store>`). A cart
saved before stores existed is claimed once (`POST /v1/carts/{id}/claim`): it is
bound to the page's store, or split per store when it held items from several.

## Designing the cart page

In the Site Builder, open a page and choose **Cart page** in the page toggle.
The layout grid, looks (per screen size), custom CSS, header and footer work
like the PDP designer. Components: title, lines, summary, checkout button,
continue shopping, note, back link and breadcrumbs. Published at
`/p/<page>/cart`.

## Connecting Stripe

**Payments** is its own page in the console (sidebar → Payments), not part of
Settings. Pick the store, then the provider tab: **Stripe** today; **UPI**
(India) and **Shopify Payments** are listed as planned, because the right
provider depends on the country you sell in. The Stripe tab has a
step-by-step *How to set up Stripe* guide above the form. Then:

1. Mode **Test** and a `sk_test_…` (or restricted `rk_test_…`) key.
2. In Stripe, add a webhook endpoint at the URL shown under the keys, for
   `checkout.session.completed`, `checkout.session.async_payment_succeeded`,
   `checkout.session.async_payment_failed`, `checkout.session.expired` and
   `charge.refunded`. Paste its signing secret (`whsec_…`). The URL appears
   only after the first save, so the secret is optional on save — but
   checkout stays off until it is saved. Running locally, Stripe can't reach
   `localhost`: use `stripe listen --forward-to <webhook URL>` and its `whsec_…`.
3. Choose **tax** and **shipping** explicitly — there is no default:
   - Tax: *Stripe adds tax* (prices exclude tax, Stripe Tax on), *prices include
     tax*, or *no tax*.
   - Shipping: *Stripe shipping rates* (`shr_…` ids), *one fixed rate*, or
     *none*; plus the countries you ship to.
4. **Default currency** (required, e.g. `USD`): used for products whose
   price has no currency.
5. Stock: *Stop checkout* when an item's stock can't be confirmed (live stock
   or an `in_stock`/`available` field), or *Treat it as in stock*.

Keys are write-only and stored encrypted with `CONNECTOR_SECRET_KEY`;
`python -m isp.services.infra.connector_secrets rotate --old-key …` re-encrypts
them along with connector secrets. Only one active connection per store.

## What happens on Checkout

1. The shopper's browser sends `POST /v1/carts/{id}/checkout` with an
   idempotency key it keeps until it gets a definite answer.
2. ISP reprices every line from the index (and live price/stock when set up),
   writes changed prices back to the cart, and freezes an order: lines, totals
   and the connection's rules at that moment.
   The order has exactly one currency: the cart's, else the first line's,
   else the store default. If any repriced line is in another currency,
   checkout stops ("Your cart mixes currencies") and no order is made.
   Every line must still be sold by the cart's store.
3. ISP stores the provider idempotency key, then creates the Stripe Checkout
   Session. The session closes 60 minutes after the attempt started, and
   carries `order_id`, `attempt_id` and `cart_id` in its metadata; webhooks
   echo them back, and a payment naming another cart is flagged for review
   and never cleans up a cart. Retries use the rules frozen on the order; if
   the store's keys changed meanwhile, the order is flagged instead of retried. One live attempt per cart version: double clicks and retries get
   the same session. When the cart changed, an older version's page is never
   reused: ISP expires it at Stripe and reads its state back before making a
   new one. If it was already paid, or Stripe can't confirm it's closed,
   checkout stays blocked (409) until it can.
4. A timeout or provider error is *unknown*, not failed: ISP reconciles it in
   the background (`CHECKOUT_RECONCILE_ENABLED`, every 60 s) without creating a
   second session.
5. The shopper pays on Stripe and returns to `/p/<page>/checkout/success`,
   which says the payment is being confirmed. Only verified webhooks change the
   payment state.

## Orders

**Orders** is its own app ([`orders/`](../orders/README.md), port 4323),
opened from the console sidebar in a new tab like the Site Builder, so order
work (receipts, refunds, fulfilment) grows there without touching the console.

- **States:** pending, **awaiting payment** (Stripe finished the checkout but
  the money hasn't arrived, e.g. a bank debit still settling — don't fulfil),
  paid, failed, refunded, **needs review** (Stripe's totals differ from the
  frozen order, or the payment names another cart) and **late payment** (paid
  after the checkout was closed).
- **Find orders:** search by order number, product name or Stripe payment id;
  filter by status, store and date range; sort by date or total; 50 per page.
  Filters live in the address bar, so a filtered list can be bookmarked.
- **Order details:** lines, totals, cart id and the Stripe payment id with a
  link to the Stripe dashboard.
- **Print:** a paid order prints as a receipt; anything else prints as an
  order summary marked NOT PAID.
- Payment events that arrive before ISP knows the payment (e.g. a refund
  before the paid event) are kept and applied once it does. When an order is paid,
the purchased quantities are removed from the cart once — items added
afterwards stay.

Totals are integers in the currency's minor unit (cents; yen for JPY; fils for
KWD). Discounts and promotion codes are off.

## API

| Method | Path | Auth |
|---|---|---|
| POST | `/v1/carts/{id}/checkout` | public |
| GET | `/v1/checkout/available?page_id=` | public |
| GET | `/v1/checkout/attempts/{id}` and `/order` | public (read only) |
| POST | `/v1/payments/webhook/{connection_id}` | signature |
| GET/POST | `/v1/stores`, PUT `/v1/stores/indexes/{id}` | admin |
| GET/POST/PATCH/DELETE | `/v1/payment-connections` | admin |
| GET | `/v1/orders`, `/v1/orders/{id}` | admin |
| GET | `/v1/orders/search?q=&status=&store_id=&since=&until=&sort=&offset=&limit=` | admin |

## Production notes

- Set `SITEBUILDER_URL` to the public Site Builder URL (return URLs).
- Build the console with `PUBLIC_ORDERS_URL` (the Orders app's public URL)
  and the Orders app with `PUBLIC_ISP_API_URL` / `PUBLIC_ISP_UI_URL`.
- The webhook path must be reachable from Stripe at the API's public URL.
- Test end to end in test mode, then switch to live with live keys and a live
  webhook secret.
