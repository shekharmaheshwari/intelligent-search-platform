# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Saved live stock settings. Auth secrets are encrypted with the connector key
(``connector_secrets``) and never returned: the API gets ``<field>_saved``.
"""
from __future__ import annotations

import json

from isp.models.index import RestAuthConfig
from isp.models.live_stock import AUTH_SECRET_FIELDS, LiveStockConfig, LiveStockUpdate
from isp.services.infra import connector_secrets
from isp.services.infra.database import get_pool


async def _load_raw(index_id: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        raw = await conn.fetchval("SELECT config FROM index_live_stock WHERE index_id = $1", index_id)
    if raw is None:
        return None
    return json.loads(raw) if isinstance(raw, str) else dict(raw)


async def get_config(index_id: str) -> LiveStockConfig:
    """Settings with secrets decrypted, for making requests. Defaults when none are saved."""
    raw = await _load_raw(index_id)
    if not raw:
        return LiveStockConfig()
    auth = dict(raw.get("auth") or {})
    for field in AUTH_SECRET_FIELDS:
        auth[field] = await connector_secrets.reveal(auth.get(field))
    return LiveStockConfig(**{**raw, "auth": auth})


async def get_public(index_id: str) -> dict:
    """Settings safe to send to the console: secrets blanked, ``<field>_saved`` set."""
    raw = await _load_raw(index_id) or {}
    cfg = LiveStockConfig(**raw).model_dump()
    auth = cfg["auth"]
    for field in AUTH_SECRET_FIELDS:
        auth[f"{field}_saved"] = bool(auth.get(field))
        auth[field] = ""
    return cfg


async def save(index_id: str, body: LiveStockUpdate) -> dict:
    saved_auth = ((await _load_raw(index_id)) or {}).get("auth") or {}
    sent = dict(body.auth or {})
    auth: dict = {k: v for k, v in sent.items() if not k.endswith("_saved")}
    for field in AUTH_SECRET_FIELDS:
        value = sent.get(field)
        auth[field] = (saved_auth.get(field) or "") if value is None else await connector_secrets.seal(str(value).strip())
    plain = RestAuthConfig(**{k: v for k, v in auth.items() if k not in AUTH_SECRET_FIELDS}).model_dump()
    cfg = body.model_dump(exclude={"auth"})
    cfg["auth"] = {**plain, **{f: auth[f] for f in AUTH_SECRET_FIELDS}}
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO index_live_stock (index_id, config) VALUES ($1, $2)
               ON CONFLICT (index_id) DO UPDATE SET config = EXCLUDED.config, updated_at = now()""",
            index_id, json.dumps(cfg))
    from isp.services.infra.live_stock.lookup import clear_cache
    clear_cache(index_id)
    return await get_public(index_id)
