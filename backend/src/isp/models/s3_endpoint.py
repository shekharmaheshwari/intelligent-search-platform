# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Rules for the S3 connector's custom ``endpoint_url`` (MinIO, LocalStack and
other S3-compatible stores).

boto3 signs every request with the identity in use and, for temporary
credentials (an IAM role), sends the access key id and session token with it.
So ISP's own AWS identity is only ever sent to AWS itself, to this machine, or
to an endpoint the operator trusts in ``S3_TRUSTED_ENDPOINTS``; any other
custom endpoint needs keys entered for the run.

``S3_TRUSTED_ENDPOINTS``: comma-separated host names (``minio``,
``storage.example.com``). Those hosts may also use plain ``http://``.
"""
from __future__ import annotations

import os
from urllib.parse import urlsplit

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def trusted_hosts() -> frozenset[str]:
    """This machine plus the hosts listed in ``S3_TRUSTED_ENDPOINTS``."""
    listed = (h.strip().lower() for h in os.getenv("S3_TRUSTED_ENDPOINTS", "").split(","))
    return LOCAL_HOSTS | {h for h in listed if h}


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def check_endpoint_url(url: str) -> str:
    """
    The URL itself, or ValueError: https anywhere, http only for trusted hosts,
    and never user:password in the URL.
    """
    url = (url or "").strip()
    if not url:
        return ""
    parts = urlsplit(url)
    if parts.scheme not in ("https", "http") or not parts.hostname:
        raise ValueError("endpoint_url must be an http(s) URL, e.g. https://s3.example.com")
    if parts.username or parts.password:
        raise ValueError("endpoint_url must not contain a user name or password")
    if parts.scheme == "http" and parts.hostname.lower() not in trusted_hosts():
        raise ValueError(
            "endpoint_url must use https:// — plain http:// is allowed only for localhost "
            "or a host listed in S3_TRUSTED_ENDPOINTS")
    return url


def may_use_default_identity(url: str) -> bool:
    """Whether ISP's own AWS identity (IAM role, env keys) may be sent to this endpoint."""
    return not url or host_of(url) in trusted_hosts()
