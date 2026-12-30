# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
S3 connector custom endpoints (models/s3_endpoint.py):
  - endpoint_url: https anywhere; http only for localhost / S3_TRUSTED_ENDPOINTS; no user:password
  - ISP's own AWS identity is never sent to an untrusted custom endpoint
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from isp.models import S3ConnectorConfig
from isp.services.infra import s3_connector as s3c

KEYS = {"access_key_id": "AKIAEXAMPLE", "secret_access_key": "s3cr3t"}


def _cfg(**over) -> S3ConnectorConfig:
    return S3ConnectorConfig(bucket="b", **over)


@pytest.fixture
def boto_calls(monkeypatch):
    import boto3
    calls = []
    monkeypatch.setattr(boto3, "client", lambda *a, **kw: calls.append(kw))
    return calls


@pytest.mark.parametrize("url", ["", "https://s3.example.com", "https://minio.internal:9000/",
                                 "http://localhost:9000", "http://127.0.0.1:9000"])
def test_accepted_endpoints(url):
    assert _cfg(endpoint_url=url).endpoint_url == url


@pytest.mark.parametrize("url", ["http://s3.example.com", "http://169.254.169.254/", "ftp://host/x",
                                 "s3.example.com", "https://user:pw@s3.example.com"])
def test_rejected_endpoints(url):
    with pytest.raises(ValidationError):
        _cfg(endpoint_url=url)


def test_trusted_host_may_use_http(monkeypatch):
    monkeypatch.setenv("S3_TRUSTED_ENDPOINTS", "minio, storage.example.com")
    assert _cfg(endpoint_url="http://minio:9000").endpoint_url == "http://minio:9000"
    with pytest.raises(ValidationError):
        _cfg(endpoint_url="http://other:9000")


def test_untrusted_endpoint_without_keys_never_builds_a_client(boto_calls):
    with pytest.raises(RuntimeError, match="needs an access key"):
        s3c._client(_cfg(endpoint_url="https://s3.example.com"))
    assert boto_calls == []


def test_untrusted_endpoint_with_per_run_keys(boto_calls):
    s3c._client(_cfg(endpoint_url="https://s3.example.com"), KEYS)
    assert boto_calls[0]["endpoint_url"] == "https://s3.example.com"
    assert boto_calls[0]["aws_access_key_id"] == "AKIAEXAMPLE"


def test_default_identity_for_aws_localhost_and_trusted_hosts(boto_calls, monkeypatch):
    monkeypatch.setenv("S3_TRUSTED_ENDPOINTS", "minio")
    s3c._client(_cfg())
    s3c._client(_cfg(endpoint_url="http://localhost:9000"))
    s3c._client(_cfg(endpoint_url="http://minio:9000"))
    assert len(boto_calls) == 3
    assert not any(k.startswith("aws_") for kw in boto_calls for k in kw)


async def test_ingest_reports_the_missing_keys(boto_calls):
    with pytest.raises(RuntimeError, match="needs an access key"):
        await s3c.fetch_raw_items(_cfg(endpoint_url="https://s3.example.com"))
