# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
API-key authentication and rate limiting for the MCP endpoint.

Every MCP request must carry an ISP API key, created per index via
``POST /v1/indexes/{id}/api-keys``. The key decides
which index the agent can read, so tools never take an index id from the agent.

Accepted headers (first match wins):
  ``Authorization: Bearer isp_…``  — what most MCP clients send
  ``X-API-Key: isp_…``

Keys are stored as SHA-256 hashes; the plaintext key is never logged.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass

from cachetools import TTLCache

log = logging.getLogger(__name__)

# Requests per minute per API key. Protects the search backend from runaway
# agent loops. Fails open if Redis is unavailable, like public image search.
RATE_LIMIT_PER_MINUTE = 120

# Revoked keys stop working within this many seconds.
_KEY_CACHE_TTL = 30
_key_cache: TTLCache = TTLCache(maxsize=1024, ttl=_KEY_CACHE_TTL)

# Key under which the resolved key is stored in the ASGI scope for tools to read.
SCOPE_KEY = "isp_mcp_key"


@dataclass(frozen=True)
class ApiKey:
    """The index an API key grants read access to."""
    key_id: str
    index_id: str
    label: str


def extract_key(headers: dict[str, str]) -> str | None:
    """Return the API key from ``Authorization: Bearer`` or ``X-API-Key``, if any."""
    auth = headers.get("authorization", "")
    if auth[:7].lower() == "bearer ":
        token = auth[7:].strip()
        if token:
            return token
    key = headers.get("x-api-key", "").strip()
    return key or None


def hash_key(plaintext: str) -> str:
    return hashlib.sha256(plaintext.encode()).hexdigest()


async def lookup_key(plaintext: str) -> ApiKey | None:
    """Resolve a plaintext key to its index. Cached briefly; None if unknown."""
    digest = hash_key(plaintext)
    if digest in _key_cache:
        return _key_cache[digest]
    from isp.services.infra.database import get_pool
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, index_id, label FROM api_keys WHERE key_hash = $1", digest,
        )
    found = ApiKey(row["id"], row["index_id"], row["label"]) if row else None
    _key_cache[digest] = found
    return found


async def rate_limited(key_id: str) -> bool:
    """True when this key has used up its requests for the current minute."""
    try:
        from isp.services.infra import embedding_service
        redis = await embedding_service._get_redis()
        if redis is None:
            return False
        bucket = f"isp:mcp:{key_id}:{int(time.time() // 60)}"
        n = await redis.incr(bucket)
        if n == 1:
            await redis.expire(bucket, 70)
        return n > RATE_LIMIT_PER_MINUTE
    except Exception:
        return False


async def _send_json(send, status: int, body: dict, extra_headers: list | None = None) -> None:
    payload = json.dumps(body).encode()
    headers = [(b"content-type", b"application/json"),
               (b"content-length", str(len(payload)).encode())]
    headers += extra_headers or []
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": payload})


class ApiKeyMiddleware:
    """
    ASGI wrapper around the MCP app: rejects requests without a valid key (401),
    rate limits per key (429), and stores the resolved :class:`ApiKey` in the
    scope so tools know which index to read.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") == "OPTIONS":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        plaintext = extract_key(headers)
        key = await lookup_key(plaintext) if plaintext else None
        if key is None:
            await _send_json(
                send, 401,
                {"error": "A valid ISP API key is required. Send it as 'Authorization: Bearer <key>'."},
                [(b"www-authenticate", b'Bearer realm="isp-mcp"')],
            )
            return
        if await rate_limited(key.key_id):
            await _send_json(send, 429, {"error": "Rate limit exceeded. Try again in a minute."},
                             [(b"retry-after", b"60")])
            return
        scope.setdefault("state", {})[SCOPE_KEY] = key
        await self.app(scope, receive, send)
