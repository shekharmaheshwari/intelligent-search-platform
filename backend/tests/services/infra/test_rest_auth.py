# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""REST connector authentication: API key and OAuth 2.0 token call."""
import asyncio, base64, json
from urllib.parse import parse_qs

import httpx
import pytest

from isp.models import RestConnectorConfig
from isp.services.infra import rest_auth, rest_connector

DATA_URL = "https://api.example.com/products"
TOKEN_URL = "https://auth.example.com/oauth/token"


@pytest.fixture(autouse=True)
def _clear_cache():
    rest_auth.clear_token_cache()
    yield
    rest_auth.clear_token_cache()


@pytest.fixture
def server(monkeypatch):
    """Fake API: records every request; data endpoint wants the latest issued token."""
    state = {"requests": [], "tokens_issued": 0, "valid": None, "token_body": {},
             "token_response": None,   # an httpx.Response to return from the token URL instead
             "data_status": None,      # force this status from the data URL
             "check_auth": True}       # data URL rejects requests without the latest token

    def handler(req: httpx.Request) -> httpx.Response:
        state["requests"].append(req)
        if str(req.url).startswith(TOKEN_URL):
            if state["token_response"] is not None:
                return state["token_response"]
            state["tokens_issued"] += 1
            tok = f"tok{state['tokens_issued']}"
            state["valid"] = state.get("accept") or tok
            return httpx.Response(200, json={"access_token": tok, "expires_in": 3600,
                                             **state["token_body"]})
        if state["data_status"]:
            return httpx.Response(state["data_status"])
        auth = req.headers.get("Authorization", "")
        if state["check_auth"] and state["valid"] and auth != f"Bearer {state['valid']}":
            return httpx.Response(401)
        return httpx.Response(200, json={"items": [{"id": 1, "title": "A"}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(rest_connector.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return state


def _fetch(cfg: dict):
    return asyncio.run(rest_connector.fetch_raw_items(RestConnectorConfig(url=DATA_URL, **cfg)))


def _token_form(req: httpx.Request) -> dict:
    return {k: v[0] for k, v in parse_qs(req.content.decode()).items()}


def test_api_key_in_header(server):
    _fetch({"auth": {"type": "api_key", "key_name": "X-API-Key", "key_value": "k1"}})
    assert server["requests"][0].headers["X-API-Key"] == "k1"


def test_api_key_in_query(server):
    _fetch({"auth": {"type": "api_key", "key_name": "api_key", "key_value": "k1", "key_in": "query"}})
    assert server["requests"][0].url.params["api_key"] == "k1"


def test_oauth_client_credentials_calls_token_url_first(server):
    items = _fetch({"auth": {"type": "oauth2", "token_url": TOKEN_URL, "client_id": "cid",
                             "client_secret": "sec", "scope": "read"}})
    assert items == [{"id": 1, "title": "A"}]
    tok_req, data_req = server["requests"]
    assert _token_form(tok_req) == {"grant_type": "client_credentials", "client_id": "cid",
                                    "client_secret": "sec", "scope": "read"}
    assert data_req.headers["Authorization"] == "Bearer tok1"


def test_oauth_token_is_cached_between_fetches(server):
    cfg = {"auth": {"type": "oauth2", "token_url": TOKEN_URL, "client_id": "cid", "client_secret": "s"}}
    _fetch(cfg)
    _fetch(cfg)
    assert server["tokens_issued"] == 1


def test_oauth_basic_client_auth(server):
    _fetch({"auth": {"type": "oauth2", "token_url": TOKEN_URL, "client_id": "cid",
                     "client_secret": "sec", "client_auth": "basic"}})
    tok_req = server["requests"][0]
    assert tok_req.headers["Authorization"] == "Basic " + base64.b64encode(b"cid:sec").decode()
    assert "client_secret" not in _token_form(tok_req)


def test_custom_token_api_with_json_body_and_nested_token(server):
    server["token_body"] = {"data": {"jwt": "nested"}}
    server["accept"] = "nested"   # data endpoint only accepts the nested token
    _fetch({"auth": {"type": "oauth2", "token_url": TOKEN_URL, "body_format": "json",
                     "grant_type": "password", "username": "u", "password": "p",
                     "token_field": "data.jwt"}})
    tok_req, data_req = server["requests"][:2]
    assert json.loads(tok_req.content)["username"] == "u"
    assert data_req.headers["Authorization"] == "Bearer nested"


def test_oauth_refreshes_token_once_on_401(server):
    cfg = {"auth": {"type": "oauth2", "token_url": TOKEN_URL, "client_id": "cid", "client_secret": "s"}}
    _fetch(cfg)
    server["valid"] = "revoked-elsewhere"   # cached tok1 is now rejected
    # Next token issued becomes valid, so the retry succeeds.
    _fetch(cfg)
    assert server["tokens_issued"] == 2
    assert server["requests"][-1].headers["Authorization"] == "Bearer tok2"


def test_token_error_is_reported(server, monkeypatch):
    with pytest.raises(rest_auth.AuthError, match="token URL"):
        _fetch({"auth": {"type": "oauth2"}})


def test_no_auth_keeps_existing_behaviour(server):
    _fetch({"headers": {"Authorization": "Bearer static"}})
    assert server["requests"][0].headers["Authorization"] == "Bearer static"


def test_query_api_key_keeps_existing_url_params(server):
    asyncio.run(rest_connector.fetch_raw_items(RestConnectorConfig(
        url=DATA_URL + "?page=2&limit=50",
        auth={"type": "api_key", "key_name": "api_key", "key_value": "k1", "key_in": "query"})))
    params = server["requests"][0].url.params
    assert (params["page"], params["limit"], params["api_key"]) == ("2", "50", "k1")


def test_generated_auth_header_replaces_saved_header_case_insensitively(server):
    _fetch({"headers": {"authorization": "Bearer stale"},
            "auth": {"type": "oauth2", "token_url": TOKEN_URL, "client_id": "c", "client_secret": "s"}})
    data_req = server["requests"][1]
    assert data_req.headers.get_list("authorization") == ["Bearer tok1"]


def test_rotated_refresh_token_is_used_next_time_and_saved(server):
    server["token_body"] = {"refresh_token": "rt2"}
    saved = []

    async def saver(rt):
        saved.append(rt)

    cfg = RestConnectorConfig(url=DATA_URL, auth={
        "type": "oauth2", "token_url": TOKEN_URL, "grant_type": "refresh_token", "refresh_token": "rt1"})
    asyncio.run(rest_connector.fetch_raw_items(cfg, on_refresh_token=saver))
    assert saved == ["rt2"]

    server["token_body"] = {"refresh_token": "rt3"}
    rest_auth._token_cache.clear()          # access token expired; refresh token rotation stays
    asyncio.run(rest_connector.fetch_raw_items(cfg, on_refresh_token=saver))
    second_token_req = [r for r in server["requests"] if str(r.url).startswith(TOKEN_URL)][1]
    assert _token_form(second_token_req)["refresh_token"] == "rt2"
    assert saved == ["rt2", "rt3"]


def test_router_saver_writes_rotated_token_to_stored_connector(monkeypatch):
    from types import SimpleNamespace
    pytest.importorskip("redis")
    from isp.routers import indexes

    meta = SimpleNamespace(connectors=[{"type": "rest", "url": DATA_URL, "auth": {
        "type": "oauth2", "grant_type": "refresh_token", "refresh_token": "rt1"}}])
    updates = []

    async def get_index(_id):
        return meta

    async def update_index(m):
        updates.append(m)

    monkeypatch.setattr(indexes.index_service, "get_index", get_index)
    monkeypatch.setattr(indexes.index_service, "update_index", update_index)

    cfg = RestConnectorConfig(**meta.connectors[0])
    save = indexes._refresh_token_saver("idx1", cfg)
    asyncio.run(save("rt2"))
    asyncio.run(save("rt3"))
    assert meta.connectors[0]["auth"]["refresh_token"] == "rt3"
    assert len(updates) == 2
    assert indexes._refresh_token_saver("idx1", RestConnectorConfig(url=DATA_URL)) is None


# ── Token endpoint errors ────────────────────────────────────────────────────

OAUTH = {"type": "oauth2", "token_url": TOKEN_URL, "client_id": "cid", "client_secret": "sec"}


def test_token_http_error_is_reported_with_server_message(server):
    server["token_response"] = httpx.Response(401, json={"error": "invalid_client"})
    with pytest.raises(rest_auth.AuthError, match=r"HTTP 401.*invalid_client"):
        _fetch({"auth": OAUTH})
    assert len(server["requests"]) == 1          # data URL never called


def test_token_response_not_json(server):
    server["token_response"] = httpx.Response(200, text="<html>login</html>")
    with pytest.raises(rest_auth.AuthError, match="not JSON"):
        _fetch({"auth": OAUTH})


def test_token_missing_at_configured_field(server):
    server["token_response"] = httpx.Response(200, json={"token": "x"})
    with pytest.raises(rest_auth.AuthError, match="No token found at 'access_token'"):
        _fetch({"auth": OAUTH})


def test_token_field_that_is_not_a_string_is_rejected(server):
    server["token_response"] = httpx.Response(200, json={"access_token": {"nested": "x"}})
    with pytest.raises(rest_auth.AuthError, match="No token found"):
        _fetch({"auth": OAUTH})


def test_missing_expires_in_uses_default_ttl(server, monkeypatch):
    server["token_response"] = httpx.Response(200, json={"access_token": "t"})
    server["check_auth"] = False
    now = 1_000_000.0
    monkeypatch.setattr(rest_auth.time, "time", lambda: now)
    _fetch({"auth": OAUTH})
    (_tok, expires_at), = rest_auth._token_cache.values()
    assert expires_at == now + rest_auth._DEFAULT_TTL_S - rest_auth._EXPIRY_MARGIN_S


def test_expired_cached_token_is_fetched_again(server, monkeypatch):
    clock = {"t": 1_000_000.0}
    monkeypatch.setattr(rest_auth.time, "time", lambda: clock["t"])
    _fetch({"auth": OAUTH})
    clock["t"] += 3600                       # past expires_in - margin
    _fetch({"auth": OAUTH})
    assert server["tokens_issued"] == 2


def test_non_numeric_expires_in_falls_back_to_default(server):
    server["token_body"] = {"expires_in": "soon"}
    _fetch({"auth": OAUTH})                  # must not raise
    assert server["tokens_issued"] == 1


# ── Custom token settings ────────────────────────────────────────────────────

def test_custom_header_name_and_prefix(server):
    server["check_auth"] = False
    _fetch({"auth": {**OAUTH, "header_name": "X-Auth-Token", "token_prefix": "Token"}})
    data_req = server["requests"][1]
    assert data_req.headers["X-Auth-Token"] == "Token tok1"
    assert "Authorization" not in data_req.headers


def test_empty_prefix_sends_bare_token(server):
    server["check_auth"] = False
    _fetch({"auth": {**OAUTH, "token_prefix": ""}})
    assert server["requests"][1].headers["Authorization"] == "tok1"


def test_scope_audience_extra_params_and_token_headers_are_sent(server):
    _fetch({"auth": {**OAUTH, "scope": "read", "audience": "https://api",
                     "extra_params": {"resource": "products"},
                     "token_headers": {"X-Tenant": "acme"}}})
    tok_req = server["requests"][0]
    form = _token_form(tok_req)
    assert (form["scope"], form["audience"], form["resource"]) == ("read", "https://api", "products")
    assert tok_req.headers["X-Tenant"] == "acme"


def test_password_grant_sends_username_and_password(server):
    _fetch({"auth": {"type": "oauth2", "token_url": TOKEN_URL, "grant_type": "password",
                     "username": "u", "password": "p"}})
    form = _token_form(server["requests"][0])
    assert (form["grant_type"], form["username"], form["password"]) == ("password", "u", "p")


def test_changed_credentials_do_not_reuse_cached_token(server):
    _fetch({"auth": OAUTH})
    _fetch({"auth": {**OAUTH, "client_secret": "rotated"}})
    assert server["tokens_issued"] == 2


# ── API key and retries ──────────────────────────────────────────────────────

@pytest.mark.parametrize("auth", [
    {"type": "api_key", "key_name": "X-API-Key", "key_value": ""},
    {"type": "api_key", "key_name": "", "key_value": "k1"},
])
def test_api_key_needs_name_and_value(server, auth):
    with pytest.raises(rest_auth.AuthError, match="key name and a key value"):
        _fetch({"auth": auth})
    assert server["requests"] == []


def test_api_key_401_is_not_retried(server):
    server["data_status"] = 401
    with pytest.raises(httpx.HTTPStatusError):
        _fetch({"auth": {"type": "api_key", "key_name": "X-API-Key", "key_value": "k1"}})
    assert len(server["requests"]) == 1


def test_oauth_retries_only_once_when_401_persists(server):
    server["data_status"] = 401
    with pytest.raises(httpx.HTTPStatusError):
        _fetch({"auth": OAUTH})
    kinds = ["token" if str(r.url).startswith(TOKEN_URL) else "data" for r in server["requests"]]
    assert kinds == ["token", "data", "token", "data"]


def test_api_key_header_replaces_saved_header_case_insensitively(server):
    _fetch({"headers": {"x-api-key": "stale"},
            "auth": {"type": "api_key", "key_name": "X-API-Key", "key_value": "k1"}})
    assert server["requests"][0].headers.get_list("x-api-key") == ["k1"]


def test_none_auth_type_sends_no_auth(server):
    _fetch({"auth": {"type": "none"}})
    assert "Authorization" not in server["requests"][0].headers

