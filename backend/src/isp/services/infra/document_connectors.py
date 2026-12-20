# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Connectors that return a finished list of ISP documents in one go (Google
Sheets, Shopify). Ingest and rebuild share one code path for them; this module
picks the connector by type, so adding one does not touch the routers.
"""
from __future__ import annotations

from isp.models import GSheetConnectorConfig, ShopifyConnectorConfig
from isp.services.infra import gsheet_connector, shopify_connector

TYPES = ("gsheet", "shopify")

# Rebuild error when a source returns nothing.
EMPTY_MESSAGE = {
    "gsheet":  "0 rows fetched — check the spreadsheet ID and sheet name.",
    "shopify": "0 products fetched — check the store URL (and access token, if the store needs one).",
}


async def fetch_docs(ctype: str, cfg_data: dict) -> list[dict]:
    """Documents from the connector of type ``ctype`` (one of :data:`TYPES`)."""
    if ctype == "gsheet":
        return await gsheet_connector.fetch_and_parse(GSheetConnectorConfig(**cfg_data))
    if ctype == "shopify":
        return await shopify_connector.fetch_and_parse(ShopifyConnectorConfig(**cfg_data))
    raise ValueError(f"Not a document connector: {ctype}")
