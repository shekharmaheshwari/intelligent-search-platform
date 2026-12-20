# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Shopify connector: read a store's products and return ISP documents.

Two ways in, chosen by whether an Admin API access token is set:

* **Storefront (no token)** — the public ``/products.json`` most Shopify stores
  serve (:mod:`.storefront`). Only published products.
* **Admin API (token)** — the GraphQL Admin API with ``X-Shopify-Access-Token``
  (:mod:`.admin`), a custom app's token with ``read_products``.

Modules:
    client      HTTP client, store host, retries on 429/5xx, THROTTLED handling
    storefront  /products.json pagination
    admin       GraphQL product and remaining-variant pagination
    mapping     Shopify product → ISP document
    connector   fetch_raw_items / fetch_and_parse: coordinates the above

Pure infrastructure: no router or domain imports.
"""
from isp.services.infra.shopify.client import store_host
from isp.services.infra.shopify.connector import fetch_and_parse, fetch_raw_items
from isp.services.infra.shopify.mapping import plain_text, to_document

__all__ = ["store_host", "fetch_and_parse", "fetch_raw_items", "plain_text", "to_document"]
