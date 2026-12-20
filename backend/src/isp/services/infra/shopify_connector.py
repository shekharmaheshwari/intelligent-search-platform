# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Compatibility path: the Shopify connector now lives in ``isp.services.infra.shopify``."""
from isp.services.infra.shopify import (  # noqa: F401
    fetch_and_parse, fetch_raw_items, plain_text, store_host, to_document,
)
