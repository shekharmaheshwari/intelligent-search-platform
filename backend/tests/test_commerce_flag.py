# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""COMMERCE_ENABLED: on by default; off means no commerce APIs, no reconcile job, and UIs told so."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from isp import commerce
from isp.auth.middleware import AuthMiddleware
from isp.config import Settings, settings
from isp.routers import cart as cart_router
from isp.routers import features as features_router
from isp.services.domain import attempt_reconcile
from isp.services.domain.store_scope import ScopeError, pipeline_store

COMMERCE_PATHS = [("POST", "/v1/carts/c1/checkout"), ("GET", "/v1/checkout/available?page_id=p1"),
                  ("GET", "/v1/checkout/attempts/a1"), ("POST", "/v1/payments/webhook/x"),
                  ("GET", "/v1/stores"), ("GET", "/v1/payment-connections"),
                  ("GET", "/v1/orders"), ("GET", "/v1/orders/search")]


def _routes(on: bool) -> set[str]:
    app = FastAPI()
    app.include_router(cart_router.router, prefix="/v1")
    commerce.include_routers(app, on)
    return set(app.openapi()["paths"])


def _app(on: bool, auth: bool = False) -> TestClient:
    app = FastAPI()
    if auth:
        app.add_middleware(AuthMiddleware)
    app.include_router(features_router.router, prefix="/v1")
    app.include_router(cart_router.router, prefix="/v1")
    commerce.include_routers(app, on)
    return TestClient(app)


def test_on_by_default_and_can_be_turned_off(monkeypatch):
    monkeypatch.delenv("COMMERCE_ENABLED", raising=False)
    assert Settings(_env_file=None).commerce_enabled is True
    monkeypatch.setenv("COMMERCE_ENABLED", "false")
    assert Settings(_env_file=None).commerce_enabled is False


@pytest.mark.parametrize("on", [False, True])
def test_features_reports_the_setting(monkeypatch, on):
    monkeypatch.setattr(settings, "commerce_enabled", on)
    assert _app(on).get("/v1/features").json() == {"commerce": on}


def test_features_needs_no_login(monkeypatch):
    monkeypatch.setattr(settings, "commerce_enabled", False)
    assert _app(False, auth=True).get("/v1/features").status_code == 200


@pytest.mark.parametrize("method,path", COMMERCE_PATHS)
def test_commerce_apis_are_404_when_off(method, path):
    assert _app(False).request(method, path).status_code == 404


@pytest.mark.parametrize("method,path", COMMERCE_PATHS)
def test_commerce_apis_are_404_when_off_with_auth(monkeypatch, method, path):
    monkeypatch.setattr(settings, "commerce_enabled", False)
    assert _app(False, auth=True).request(method, path).status_code == 404


@pytest.mark.parametrize("path", ["/v1/stores", "/v1/payment-connections", "/v1/orders", "/v1/orders/search"])
def test_commerce_admin_apis_need_login_when_on(monkeypatch, path):
    monkeypatch.setattr(settings, "commerce_enabled", True)
    assert _app(True, auth=True).get(path).status_code == 401


def test_off_paths_match_only_commerce_prefixes(monkeypatch):
    monkeypatch.setattr(settings, "commerce_enabled", False)
    assert commerce.is_off_path("/v1/orders/o1") and commerce.is_off_path("/v1/stores")
    assert not commerce.is_off_path("/v1/ordersx") and not commerce.is_off_path("/v1/indexes")


def test_commerce_apis_are_served_when_on():
    paths = _routes(True)
    for p in ("/v1/carts/{cart_id}/checkout", "/v1/checkout/available", "/v1/payments/webhook/{connection_id}",
              "/v1/stores", "/v1/payment-connections", "/v1/orders", "/v1/orders/search"):
        assert p in paths


def test_cart_api_stays_when_off():
    paths = _routes(False)
    assert {"/v1/carts", "/v1/carts/{cart_id}", "/v1/carts/{cart_id}/items", "/v1/carts/{cart_id}/claim"} <= paths


@pytest.mark.parametrize("on", [False, True])
def test_reconcile_job_runs_only_when_on(monkeypatch, on):
    started = []
    monkeypatch.setattr(attempt_reconcile, "start", lambda: started.append(1))
    assert commerce.start_jobs(on) is on
    assert started == ([1] if on else [])


def test_pipeline_store_rule_follows_the_flag(monkeypatch):
    mixed = {"i1": "default", "i2": "s2"}
    monkeypatch.setattr(settings, "commerce_enabled", False)
    assert pipeline_store(mixed) == "default"                 # nothing is sold: mixed stores may share a pipeline
    assert pipeline_store({"i1": "s2", "i2": "s2"}) == "s2"
    assert pipeline_store({}) == "default"
    monkeypatch.setattr(settings, "commerce_enabled", True)
    with pytest.raises(ScopeError, match="same store"):
        pipeline_store(mixed)
