# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Secrets saved with a connector (e.g. a Shopify Admin API token).

* Stored **encrypted** in the connector JSON as ``enc:v1:<Fernet token>``.
* **Never returned** by the API: :func:`redact` blanks them and adds
  ``<field>_saved: true`` so the UI can show "saved" without the value.
* **Write-only** on save: a field sent as ``None`` keeps the saved value, ``""``
  removes it, anything else replaces it (:func:`prepare`).

Key: ``CONNECTOR_SECRET_KEY`` (a Fernet key) when set — recommended, and the
only option that keeps a database dump from revealing tokens. Without it a key
is generated once and kept in ``app_settings`` (same protection level as the
OpenAI key stored there), with a warning in the log.

Rotate keys with::

    python -m isp.services.infra.connector_secrets rotate --old-key <previous key>

run with ``CONNECTOR_SECRET_KEY`` set to the new key: every saved secret is
re-encrypted.
"""
from __future__ import annotations

import logging
import os
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

log = logging.getLogger(__name__)

PREFIX = "enc:v1:"
ENV_KEY = "CONNECTOR_SECRET_KEY"
_SETTINGS_KEY = "connector_secret_key"

# Connector type → fields holding secrets.
SECRET_FIELDS: dict[str, tuple[str, ...]] = {
    "shopify": ("access_token",),
}

_fernet: Fernet | None = None


async def _key() -> Fernet:
    global _fernet
    if _fernet is not None:
        return _fernet
    raw = os.getenv(ENV_KEY, "").strip()
    if not raw:
        from isp.services.domain.settings_service import get_setting, set_setting
        raw = await get_setting(_SETTINGS_KEY) or ""
        if not raw:
            raw = Fernet.generate_key().decode()
            await set_setting(_SETTINGS_KEY, raw)
        log.warning("%s is not set: connector secrets are encrypted with a key kept in the database. "
                    "Set %s to keep tokens safe if the database is copied.", ENV_KEY, ENV_KEY)
    try:
        _fernet = Fernet(raw.encode())
    except ValueError as exc:
        raise RuntimeError(f"{ENV_KEY} is not a valid Fernet key "
                           "(generate one with: python -c 'from cryptography.fernet import Fernet; "
                           "print(Fernet.generate_key().decode())')") from exc
    return _fernet


def reset_key_cache() -> None:
    """Forget the loaded key (tests, key rotation)."""
    global _fernet
    _fernet = None


def is_sealed(value: Any) -> bool:
    return isinstance(value, str) and value.startswith(PREFIX)


async def seal(value: str) -> str:
    """Encrypt ``value`` ("" stays "", already-sealed values are kept)."""
    if not value or is_sealed(value):
        return value or ""
    return PREFIX + (await _key()).encrypt(value.encode()).decode()


async def reveal(value: str | None) -> str:
    """
    Plain secret from a stored value. Values saved before encryption existed are
    returned as they are.

    Raises:
        ValueError: The value can't be decrypted with the current key.
    """
    if not value:
        return ""
    if not is_sealed(value):
        return value
    try:
        return (await _key()).decrypt(value[len(PREFIX):].encode()).decode()
    except InvalidToken as exc:
        raise ValueError("A saved connector token can't be decrypted — was CONNECTOR_SECRET_KEY changed? "
                         "Enter the token again.") from exc


async def prepare(new_cfg: dict, saved_cfg: dict | None) -> dict:
    """
    Connector config to store: secret fields resolved (``None`` = keep saved,
    ``""`` = remove, value = replace) and encrypted. Returns a new dict.
    """
    out = dict(new_cfg)
    saved = saved_cfg if saved_cfg and saved_cfg.get("type") == out.get("type") else {}
    for field in SECRET_FIELDS.get(str(out.get("type")), ()):
        value = out.get(field)
        if value is None:
            out[field] = await seal(saved.get(field) or "")
        else:
            out[field] = await seal(str(value).strip())
    return out


def redact(connector: dict) -> dict:
    """Copy of a connector safe to return from the API: secrets blanked, ``<field>_saved`` added."""
    fields = SECRET_FIELDS.get(str(connector.get("type")), ())
    if not fields:
        return connector
    out = dict(connector)
    for field in fields:
        out[f"{field}_saved"] = bool(out.get(field))
        out[field] = ""
    return out


# ── Key rotation ─────────────────────────────────────────────────────────────

async def rotate(old_key: str) -> int:
    """Re-encrypt every saved connector and payment secret from ``old_key`` to the current key; returns how many."""
    from isp.services.domain import index_service
    old = Fernet(old_key.encode())
    reset_key_cache()
    changed = 0
    for meta in await index_service.list_indexes():
        dirty = False
        for c in meta.connectors:
            for field in SECRET_FIELDS.get(str(c.get("type")), ()):
                value = c.get(field)
                if not is_sealed(value):
                    continue
                try:
                    plain = old.decrypt(value[len(PREFIX):].encode()).decode()
                except InvalidToken:
                    continue                      # already on the new key (or unknown): leave it
                c[field] = await seal(plain)
                dirty = True
                changed += 1
        if dirty:
            await index_service.update_index(meta)
    return changed + await _rotate_payment_keys(old)


async def _rotate_payment_keys(old: Fernet) -> int:
    """Re-encrypt the keys saved on payment connections; returns how many."""
    import json
    from isp.services.infra.database import get_pool
    changed = 0
    pool = await get_pool()
    async with pool.acquire() as conn:
        for row in await conn.fetch("SELECT id, secrets FROM payment_connections"):
            saved = row["secrets"] if isinstance(row["secrets"], dict) else json.loads(row["secrets"] or "{}")
            dirty = False
            for field, value in saved.items():
                if not is_sealed(value):
                    continue
                try:
                    plain = old.decrypt(value[len(PREFIX):].encode()).decode()
                except InvalidToken:
                    continue
                saved[field] = await seal(plain)
                dirty = True
                changed += 1
            if dirty:
                await conn.execute("UPDATE payment_connections SET secrets = $2::jsonb WHERE id = $1",
                                   row["id"], json.dumps(saved))
    return changed


if __name__ == "__main__":  # pragma: no cover - operator command
    import argparse
    import asyncio

    parser = argparse.ArgumentParser(description="Connector secret maintenance")
    sub = parser.add_subparsers(dest="cmd", required=True)
    rot = sub.add_parser("rotate", help="re-encrypt saved secrets with CONNECTOR_SECRET_KEY")
    rot.add_argument("--old-key", required=True)
    args = parser.parse_args()
    if not os.getenv(ENV_KEY):
        raise SystemExit(f"Set {ENV_KEY} to the new key first.")
    print(f"Re-encrypted {asyncio.run(rotate(args.old_key))} secret(s).")
