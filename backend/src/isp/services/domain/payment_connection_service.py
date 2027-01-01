# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
A store's payment connections. Keys are write-only and stored encrypted
(connector_secrets: CONNECTOR_SECRET_KEY); the API only says whether each is saved.
"""
from __future__ import annotations

import json
from typing import NamedTuple

import asyncpg

from isp.models.payment_connection import (
    PaymentConnection, PaymentConnectionIn, PaymentConnectionPatch, PaymentSecretsIn, PaymentSettings,
)
from isp.services.infra import connector_secrets as secrets
from isp.services.infra.database import get_pool
from isp.services.infra.payments import adapter
from isp.services.infra.payments.base import Connection

SECRET_FIELDS = ("secret_key", "webhook_secret")


class Loaded(NamedTuple):
    """A saved connection: the provider name, the library connection (provider config and keys)
    and ISP's full settings (checkout rules such as stock policy and default currency)."""
    provider: str
    connection: Connection
    settings: PaymentSettings


class ConnectionError_(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _settings(raw) -> PaymentSettings:
    return PaymentSettings.model_validate(json.loads(raw) if isinstance(raw, str) else raw)


def _public(r) -> PaymentConnection:
    saved = json.loads(r["secrets"]) if isinstance(r["secrets"], str) else (r["secrets"] or {})
    return PaymentConnection(id=r["id"], store_id=r["store_id"], provider=r["provider"], name=r["name"],
                             mode=r["mode"], settings=_settings(r["settings"]), active=r["active"],
                             secret_key_saved=bool(saved.get("secret_key")),
                             webhook_secret_saved=bool(saved.get("webhook_secret")),
                             webhook_path=f"/v1/payments/webhook/{r['id']}")


async def _sealed(new: PaymentSecretsIn | None, saved: dict) -> dict:
    out = {}
    for f in SECRET_FIELDS:
        value = getattr(new, f, None) if new else None
        out[f] = await secrets.seal(saved.get(f) or "") if value is None else await secrets.seal(value.strip())
    return out


async def _check(provider: str, mode: str, settings: PaymentSettings, sealed: dict) -> None:
    conn = Connection(id="", mode=mode, config=settings.to_provider_config(),
                      secret_key=await secrets.reveal(sealed.get("secret_key")),
                      webhook_secret=await secrets.reveal(sealed.get("webhook_secret")))
    problems = adapter(provider).check_keys(conn, for_checkout=False)
    if problems:
        raise ConnectionError_(422, "; ".join(problems))


async def list_connections(store_id: str | None = None) -> list[PaymentConnection]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM payment_connections WHERE ($1::text IS NULL OR store_id = $1) ORDER BY created_at", store_id)
    return [_public(r) for r in rows]


async def create_connection(body: PaymentConnectionIn) -> PaymentConnection:
    sealed = await _sealed(body.secrets, {})
    await _check(body.provider, body.mode, body.settings, sealed)
    pool = await get_pool()
    async with pool.acquire() as conn, conn.transaction():
        if not await conn.fetchval("SELECT 1 FROM stores WHERE id = $1", body.store_id):
            raise ConnectionError_(404, "Store not found")
        if body.active:   # one active connection per store: the new one replaces the old
            await conn.execute("UPDATE payment_connections SET active = FALSE, updated_at = now() WHERE store_id = $1 AND active", body.store_id)
        row = await conn.fetchrow(
            """INSERT INTO payment_connections (store_id, provider, name, mode, secrets, settings, active)
               VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7) RETURNING *""",
            body.store_id, body.provider, body.name.strip(), body.mode, json.dumps(sealed),
            body.settings.model_dump_json(), body.active)
    return _public(row)


async def update_connection(connection_id: str, patch: PaymentConnectionPatch) -> PaymentConnection:
    pool = await get_pool()
    async with pool.acquire() as conn, conn.transaction():
        row = await conn.fetchrow("SELECT * FROM payment_connections WHERE id = $1 FOR UPDATE", connection_id)
        if not row:
            raise ConnectionError_(404, "Payment connection not found")
        saved = json.loads(row["secrets"]) if isinstance(row["secrets"], str) else (row["secrets"] or {})
        sealed = await _sealed(patch.secrets, saved)
        mode = patch.mode or row["mode"]
        settings = patch.settings or _settings(row["settings"])
        active = row["active"] if patch.active is None else patch.active
        await _check(row["provider"], mode, settings, sealed)
        if active and not row["active"]:
            await conn.execute("UPDATE payment_connections SET active = FALSE WHERE store_id = $1 AND active", row["store_id"])
        row = await conn.fetchrow(
            """UPDATE payment_connections SET name = $2, mode = $3, secrets = $4::jsonb, settings = $5::jsonb,
                      active = $6, updated_at = now() WHERE id = $1 RETURNING *""",
            connection_id, (patch.name or row["name"]).strip(), mode, json.dumps(sealed),
            settings.model_dump_json(), active)
    return _public(row)


async def delete_connection(connection_id: str) -> None:
    """Turn a connection off. It stays, so its orders and late webhooks still resolve."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        status = await conn.execute("UPDATE payment_connections SET active = FALSE, updated_at = now() WHERE id = $1", connection_id)
    if status.endswith(" 0"):
        raise ConnectionError_(404, "Payment connection not found")


async def _load(row: asyncpg.Record) -> Loaded:
    saved = json.loads(row["secrets"]) if isinstance(row["secrets"], str) else (row["secrets"] or {})
    rules = _settings(row["settings"])
    return Loaded(row["provider"], Connection(
        id=row["id"], mode=row["mode"], config=rules.to_provider_config(),
        secret_key=await secrets.reveal(saved.get("secret_key")),
        webhook_secret=await secrets.reveal(saved.get("webhook_secret"))), rules)


async def active_for_store(conn, store_id: str) -> Loaded | None:
    row = await conn.fetchrow("SELECT * FROM payment_connections WHERE store_id = $1 AND active", store_id)
    return await _load(row) if row else None


async def by_id(conn, connection_id: str) -> Loaded | None:
    """Any connection, active or not (late webhooks of a turned-off connection still count)."""
    row = await conn.fetchrow("SELECT * FROM payment_connections WHERE id = $1", connection_id)
    return await _load(row) if row else None
