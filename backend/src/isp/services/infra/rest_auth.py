# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Authentication for the REST connector.

``apply_auth`` turns a ``RestAuthConfig`` into the extra headers and query
parameters for the data request. For OAuth 2.0 it first calls the token
endpoint and caches the token in-process until shortly before it expires, so
repeated fetches (pagination, scheduled reindex) do not request a new token
every time.
"""
from __future__ import annotations
import base64, hashlib, json, logging, time
from typing import Awaitable, Callable
import httpx
from isp.models import RestAuthConfig

log = logging.getLogger(__name__)

# Refresh this many seconds before the server-reported expiry.
_EXPIRY_MARGIN_S = 60
# Used when the token response has no ``expires_in``.
_DEFAULT_TTL_S = 300

_token_cache: dict[str, tuple[str, float]] = {}
# Latest refresh token per config, for providers that rotate refresh tokens
# (each use returns a new one and invalidates the old one).
_rotated_refresh: dict[str, str] = {}

RefreshTokenSaver = Callable[[str], Awaitable[None]]


class AuthError(RuntimeError):
    """The token request failed or returned no token."""


def _cache_key(auth: RestAuthConfig) -> str:
    """Stable key over every field that affects which token the server issues."""
    raw = json.dumps(auth.model_dump(), sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def _dig(data: object, path: str) -> object:
    """Follow a dot-separated path through nested dicts; None when missing."""
    for part in path.split("."):
        if not isinstance(data, dict):
            return None
        data = data.get(part)
    return data


def _token_request(auth: RestAuthConfig, refresh_token: str) -> tuple[dict[str, str], dict[str, str]]:
    """Build (headers, body fields) for the token call."""
    headers = {"Accept": "application/json", **auth.token_headers}
    body: dict[str, str] = {"grant_type": auth.grant_type}
    if auth.grant_type == "password":
        body["username"] = auth.username
        body["password"] = auth.password
    elif auth.grant_type == "refresh_token":
        body["refresh_token"] = refresh_token
    if auth.scope:
        body["scope"] = auth.scope
    if auth.audience:
        body["audience"] = auth.audience
    if auth.client_auth == "basic":
        creds = base64.b64encode(f"{auth.client_id}:{auth.client_secret}".encode()).decode()
        headers["Authorization"] = f"Basic {creds}"
    else:
        if auth.client_id:
            body["client_id"] = auth.client_id
        if auth.client_secret:
            body["client_secret"] = auth.client_secret
    body.update(auth.extra_params)
    return headers, body


async def fetch_token(auth: RestAuthConfig, client: httpx.AsyncClient, *, force: bool = False,
                      on_refresh_token: RefreshTokenSaver | None = None) -> str:
    """
    Return a cached token, or call ``token_url`` for a new one.

    When the response carries a new ``refresh_token`` (rotation), it is used for
    the next refresh in this process and handed to ``on_refresh_token`` so the
    caller can persist it — the old one is usually no longer valid.
    """
    key = _cache_key(auth)
    cached = _token_cache.get(key)
    if cached and not force and cached[1] > time.time():
        return cached[0]
    if not auth.token_url:
        raise AuthError("OAuth 2.0 auth needs a token URL")

    current_rt = _rotated_refresh.get(key, auth.refresh_token)
    headers, body = _token_request(auth, current_rt)
    if auth.body_format == "json":
        resp = await client.post(auth.token_url, headers=headers, json=body)
    else:
        resp = await client.post(auth.token_url, headers=headers, data=body)
    if resp.status_code >= 400:
        # The body usually explains the failure (invalid_client, invalid_scope …)
        # and never contains a token, so it is safe to surface.
        raise AuthError(f"Token request failed: HTTP {resp.status_code} {resp.text[:300]}")
    try:
        data = resp.json()
    except ValueError as e:
        raise AuthError("Token response is not JSON") from e

    token = _dig(data, auth.token_field)
    if not token or not isinstance(token, str):
        raise AuthError(f"No token found at '{auth.token_field}' in the token response")
    try:
        ttl = float(_dig(data, "expires_in") or _DEFAULT_TTL_S)
    except (TypeError, ValueError):
        ttl = _DEFAULT_TTL_S
    _token_cache[key] = (token, time.time() + max(ttl - _EXPIRY_MARGIN_S, 0))

    new_rt = _dig(data, "refresh_token")
    if auth.grant_type == "refresh_token" and isinstance(new_rt, str) and new_rt and new_rt != current_rt:
        _rotated_refresh[key] = new_rt
        if on_refresh_token:
            try:
                await on_refresh_token(new_rt)
            except Exception:
                # The token still works in this process; only a restart would lose it.
                log.error("REST auth: could not save rotated refresh token", exc_info=True)
        else:
            log.warning("REST auth: provider rotated the refresh token but no saver is set; "
                        "the new token lives only in this process")
    log.info("REST auth: fetched OAuth 2.0 token from %s (ttl=%ss)", auth.token_url, int(ttl))
    return token


async def apply_auth(auth: RestAuthConfig | None, client: httpx.AsyncClient,
                     *, force_refresh: bool = False,
                     on_refresh_token: RefreshTokenSaver | None = None,
                     ) -> tuple[dict[str, str], dict[str, str]]:
    """Return (extra headers, extra query params) for the data request."""
    if auth is None or auth.type == "none":
        return {}, {}
    if auth.type == "api_key":
        if not auth.key_name or not auth.key_value:
            raise AuthError("API key auth needs a key name and a key value")
        if auth.key_in == "query":
            return {}, {auth.key_name: auth.key_value}
        return {auth.key_name: auth.key_value}, {}
    token = await fetch_token(auth, client, force=force_refresh, on_refresh_token=on_refresh_token)
    value = f"{auth.token_prefix} {token}".strip() if auth.token_prefix else token
    return {auth.header_name or "Authorization": value}, {}


def clear_token_cache() -> None:
    """Drop all cached tokens (tests, or after credentials change)."""
    _token_cache.clear()
    _rotated_refresh.clear()
