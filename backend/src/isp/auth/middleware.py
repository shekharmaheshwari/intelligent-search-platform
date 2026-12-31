# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Auth middleware — active only when ``AUTH_ENABLED=true``.

Route protection rules (evaluated in order):
  1. OPTIONS (preflight)                             → always open (CORS handles it)
  2. /health, /auth/*, /docs, /openapi.json, /redoc → always open
  3. /v1/catalog/*, /v1/analytics/*, /v1/intent/*, /v1/suggest/* → open (PLP-facing, no auth)
  4. /v1/indexes/{id}/search/public                  → open (external search, no auth)
     /v1/indexes/{id}/search/image/public            → open (image search; rate limited per IP)
     /v1/indexes/{id}/facets                         → open (PLP-facing facet counts, no auth)
     /v1/indexes/{id}/chat, /search/overview         → open (PLP-facing; overview gated by Settings)
     GET /v1/pages/{id}/public                       → open (published Site Builder page config)
     POST /v1/pipelines/{id}/search/public           → open (pipeline search)
     GET  /v1/pipelines/{id}/public                  → open (pipeline tabs for a storefront)
     /v1/carts…, POST /v1/carts/{id}/checkout         → open (shoppers; the cart id is the key)
     GET  /v1/checkout/available, /attempts/{id}[/order] → open (shoppers; the attempt id is the key)
     POST /v1/payments/webhook/{connection_id}       → open (verified by the provider's signature)
     GET  /v1/indexes/{id}/products/{doc_id}         → open (product details page; enabled fields only)
     /v1/pipelines/{id}/search/image/public          → open (pipeline image search; rate limited per IP)
     Future: enforce X-Api-Key here when API key management UI is built.
  5. Commerce admin APIs while COMMERCE_ENABLED=false → 404 (not served)
  6. /v1/*                                           → JWT required (Bearer header)
  7. Everything else                                 → open

No existing router or handler is modified.  This middleware is registered in
``main.py`` only when ``settings.auth_enabled`` is True.
"""
from __future__ import annotations
import logging
import re

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from isp import commerce
from isp.auth.jwt_utils import verify_token

log = logging.getLogger(__name__)

_PUBLIC_PREFIXES = ("/health", "/auth/", "/docs", "/openapi.json", "/redoc")

# Routes called by PLP and external consumers — no admin JWT required
_PUBLIC_API_PREFIXES = (
    "/v1/catalog",       # facets + catalog search
    "/v1/analytics",     # impression/click logging
    "/v1/intent",        # tab intent
    "/v1/suggest",       # typeahead suggestions
    "/v1/agent",         # agent setup — uses its own Anthropic API key, no JWT needed
)
_SEARCH_PUBLIC  = re.compile(r"^/v1/indexes/[^/]+/search(/image)?/public$")
_FACETS_PUBLIC  = re.compile(r"^/v1/indexes/[^/]+/facets$")
_FIELDS_PUBLIC  = re.compile(r"^/v1/indexes/[^/]+/fields/public$")
# Keys and tier thresholds a storefront records product views under (read-only)
_AFFINITY_PUBLIC = re.compile(r"^/v1/indexes/[^/]+/affinity-dimensions/public$")
# One product for a storefront product page; only fields the index's PDP tab enables
_PRODUCT_PUBLIC = re.compile(r"^/v1/indexes/[^/]+/products/.+$")   # store ids may contain "/"
_CHAT_PUBLIC    = re.compile(r"^/v1/indexes/[^/]+/chat$")   # PLP-facing, called by end users
# PLP-facing AI overview; returns 409 (no LLM call) unless enabled in Settings → Chat Model
_OVERVIEW_PUBLIC = re.compile(r"^/v1/indexes/[^/]+/search/overview$")
# Published Site Builder page config — read-only, shoppers have no ISP login
_PAGE_PUBLIC     = re.compile(r"^/v1/pages/[^/]+/public$")
_FEATURES_PUBLIC = "/v1/features"      # which optional features are on (every UI asks)
# Pipelines: shopper search (POST) and the tab list a storefront renders (GET)
_PIPELINE_SEARCH_PUBLIC = re.compile(r"^/v1/pipelines/[^/]+/search/public$")
_PIPELINE_PUBLIC        = re.compile(r"^/v1/pipelines/[^/]+/public$")
_PIPELINE_IMAGE_PUBLIC  = re.compile(r"^/v1/pipelines/[^/]+/search/image/public$")
# Shopping carts — shoppers have no ISP login; the random cart id is the key
_CART_PUBLIC = re.compile(r"^/v1/carts(/[^/]+(/items|/claim|/checkout)?)?$")
# Checkout for shoppers (attempt id is the key) and payment webhooks (verified by signature).
_CHECKOUT_PUBLIC = re.compile(r"^/v1/checkout/(available|attempts/[^/]+(/order)?)$")
_WEBHOOK_PUBLIC = re.compile(r"^/v1/payments/webhook/[^/]+$")


def _extract_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return request.cookies.get("isp-auth-token")



class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Always pass OPTIONS through — CORS middleware handles preflight
        if request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path

        # Always open
        if any(path.startswith(p) for p in _PUBLIC_PREFIXES):
            return await call_next(request)

        # PLP-facing public routes — open without auth
        if any(path.startswith(p) for p in _PUBLIC_API_PREFIXES):
            return await call_next(request)

        # Public search, facets, fields, chat and AI overview endpoints — open without auth
        if (_SEARCH_PUBLIC.match(path) or _FACETS_PUBLIC.match(path) or _FIELDS_PUBLIC.match(path)
                or _CHAT_PUBLIC.match(path) or _OVERVIEW_PUBLIC.match(path)):
            return await call_next(request)

        if request.method == "GET" and (path == _FEATURES_PUBLIC or _PAGE_PUBLIC.match(path) or _AFFINITY_PUBLIC.match(path)
                                        or _PRODUCT_PUBLIC.match(path)):
            return await call_next(request)

        if ((request.method == "POST" and _PIPELINE_SEARCH_PUBLIC.match(path))
                or (request.method == "GET" and _PIPELINE_PUBLIC.match(path))
                or (request.method in ("GET", "POST") and _PIPELINE_IMAGE_PUBLIC.match(path))):
            return await call_next(request)

        if _CART_PUBLIC.match(path):
            return await call_next(request)

        if ((request.method == "GET" and _CHECKOUT_PUBLIC.match(path))
                or (request.method == "POST" and _WEBHOOK_PUBLIC.match(path))):
            return await call_next(request)

        # Commerce off: its admin APIs don't exist, so 404 before asking for a login
        if commerce.is_off_path(path):
            return JSONResponse({"detail": "Not Found"}, status_code=404,
                                headers={"Access-Control-Allow-Origin": "*"})

        # Admin routes — JWT
        if path.startswith("/v1/"):
            token = _extract_token(request)
            if not token:
                return JSONResponse(
                    {"detail": "Authentication required"}, status_code=401,
                    headers={"Access-Control-Allow-Origin": "*"},
                )
            try:
                verify_token(token)
            except Exception as e:
                # Log the failure reason (expired vs malformed vs tampered) for
                # triage — never log the token itself.
                log.debug("Auth token verification failed for path=%s: %s", path, e)
                return JSONResponse(
                    {"detail": "Invalid or expired token"}, status_code=401,
                    headers={"Access-Control-Allow-Origin": "*"},
                )
            return await call_next(request)

        return await call_next(request)
