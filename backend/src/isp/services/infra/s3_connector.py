# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
AWS S3 connector: list the objects under a bucket/prefix, parse each one, and
return ISP documents.

Public entry points:
- ``fetch_batches`` — streams raw records to a callback in batches, so memory
  stays flat however many objects match (what ingest and rebuild use)
- ``to_docs`` — applies the id/title/content/url field shortcuts to raw records
- ``fetch_raw_items`` / ``fetch_and_parse`` — collect everything in one list,
  matching the rest_connector / json_file_connector API

Supported object types, chosen by key extension (case-insensitive):
- ``.json``            — an array of records, a dict wrapping one array
                         (``root_key`` pins which), or a single record dict
- ``.jsonl`` ``.ndjson`` — one JSON record per line
- ``.csv`` ``.tsv``    — one record per row, first row is the header
- ``.txt`` ``.md``     — the file's text
- ``.html`` ``.htm``   — text extracted from the markup
- ``.pdf``             — text extracted from every page (scanned, image-only
                         PDFs have no text layer and are skipped — there is no OCR)
- ``.docx``            — paragraph and table text (legacy ``.doc`` is not supported)

Text-like objects (txt, md, html, pdf, docx) become one document each, with
paragraph breaks kept so the index's chunking (services/domain/chunking.py,
on by default for ``s3``) can split long ones into passages.  Text past
``max_content_chars`` is dropped, as the website connector does.

Objects with any other extension are skipped, as are "folder" placeholder keys,
empty objects, and objects larger than ``max_object_mb``.  An object that cannot
be decoded or parsed is logged and skipped so one bad file does not abort the run.
At most ``max_objects`` objects are read unless ``read_all`` is set.

Credentials are never stored in the connector config.  The caller may pass
per-run credentials (``access_key_id`` / ``secret_access_key`` / optional
``session_token``) entered by the operator for this one ingest; otherwise boto3
resolves them through its default chain: ``AWS_ACCESS_KEY_ID`` /
``AWS_SECRET_ACCESS_KEY`` env vars (local dev), then ``~/.aws/credentials``,
then the IAM role attached to the EC2 instance / ECS task (production).
The identity needs ``s3:ListBucket`` on the bucket and ``s3:GetObject`` on the prefix.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import json
import logging
import os
import re
import time
from typing import Any, Awaitable, Callable, Iterator

from isp.models import S3ConnectorConfig
from isp.models.s3_endpoint import may_use_default_identity

log = logging.getLogger(__name__)

_JSON_EXTS = (".json",)
_JSONL_EXTS = (".jsonl", ".ndjson")
_CSV_EXTS = (".csv", ".tsv")
_TEXT_EXTS = (".txt", ".md")
_HTML_EXTS = (".html", ".htm")
_PDF_EXTS = (".pdf",)
_DOCX_EXTS = (".docx",)
SUPPORTED_EXTS = (_JSON_EXTS + _JSONL_EXTS + _CSV_EXTS + _TEXT_EXTS + _HTML_EXTS
                  + _PDF_EXTS + _DOCX_EXTS)

# Text kept per object when the caller passes no limit — the chunking
# config's default ``max_content_chars``.
DEFAULT_MAX_CONTENT_CHARS = 50_000

# Fields this connector stamps on every record; never copied from field shortcuts.
_PROVENANCE_FIELDS = ("s3_key", "s3_last_modified")


def _client(cfg: S3ConnectorConfig, credentials: dict[str, str] | None = None) -> Any:
    """
    Build a boto3 S3 client.

    ``credentials`` are the operator's per-run keys; when absent or empty boto3's
    default chain (env vars, shared config, IAM role) supplies them.
    """
    # Lazy import keeps this module importable where boto3 is absent
    # (e.g. test runners that substitute a fake client).
    import boto3  # type: ignore[import]

    kwargs: dict[str, Any] = {
        "region_name": cfg.region or os.getenv("AWS_REGION") or None,
        "endpoint_url": cfg.endpoint_url or None,
    }
    creds = credentials or {}
    per_run = bool(creds.get("access_key_id") and creds.get("secret_access_key"))
    # Never send ISP's own AWS identity (IAM role, env keys) to an untrusted
    # custom endpoint: with temporary credentials boto3 sends the session token.
    if not per_run and not may_use_default_identity(cfg.endpoint_url):
        raise RuntimeError(
            "This custom S3 endpoint needs an access key and secret key for the run. "
            "ISP only uses its own AWS identity with AWS, localhost, or hosts listed in "
            "S3_TRUSTED_ENDPOINTS.")
    if per_run:
        kwargs["aws_access_key_id"] = creds["access_key_id"]
        kwargs["aws_secret_access_key"] = creds["secret_access_key"]
        if creds.get("session_token"):
            kwargs["aws_session_token"] = creds["session_token"]
    return boto3.client("s3", **kwargs)


def _friendly_error(exc: Exception, cfg: S3ConnectorConfig) -> Exception:
    """
    Map a boto3/botocore failure to an error message an operator can act on.

    Inspects the exception by shape rather than importing botocore so the
    mapping also works against fake clients in tests.
    """
    name = type(exc).__name__
    if name in ("NoCredentialsError", "PartialCredentialsError"):
        return RuntimeError(
            "No AWS credentials found. Enter an access key and secret key for this run, "
            "attach an IAM role to the instance, or set AWS_ACCESS_KEY_ID and "
            "AWS_SECRET_ACCESS_KEY in the backend environment."
        )
    response = getattr(exc, "response", None)
    code = ""
    if isinstance(response, dict):
        code = str((response.get("Error") or {}).get("Code") or "")
    if code in ("NoSuchBucket", "404"):
        return ValueError(f"S3 bucket '{cfg.bucket}' was not found — check the bucket name and region.")
    if code in ("AccessDenied", "403", "AllAccessDisabled"):
        return PermissionError(
            f"Access denied to S3 bucket '{cfg.bucket}'. The AWS identity in use needs "
            f"s3:ListBucket on the bucket and s3:GetObject on the prefix '{cfg.prefix}'."
        )
    if code in ("ExpiredToken", "TokenRefreshRequired"):
        return RuntimeError(f"The AWS session token has expired ({code}) — enter fresh credentials and run again.")
    if code in ("InvalidAccessKeyId", "SignatureDoesNotMatch", "InvalidToken"):
        return RuntimeError(f"AWS rejected the credentials ({code}) — check the access key, secret key and session token.")
    if code in ("PermanentRedirect", "AuthorizationHeaderMalformed", "IllegalLocationConstraintException"):
        return ValueError(f"S3 bucket '{cfg.bucket}' is in a different region — set the connector's region.")
    return exc


def _wanted(key: str, size: int, cfg: S3ConnectorConfig) -> bool:
    """True when the object passes the extension, pattern and size filters."""
    if key.endswith("/") or size <= 0:
        return False  # console-created "folder" placeholder or empty object
    if not key.lower().endswith(SUPPORTED_EXTS):
        return False
    if cfg.include_patterns and not any(p in key for p in cfg.include_patterns):
        return False
    if any(p in key for p in cfg.exclude_patterns):
        return False
    if size > cfg.max_object_mb * 1024 * 1024:
        log.warning("S3: skipping s3://%s/%s — %d bytes exceeds max_object_mb=%d",
                    cfg.bucket, key, size, cfg.max_object_mb)
        return False
    return True


def _iter_objects(client: Any, cfg: S3ConnectorConfig) -> Iterator[dict]:
    """
    Yield matching objects in key order, one listing page at a time.

    Lazy so that ``read_all`` on a very large bucket never holds the whole
    listing in memory.  Stops after ``max_objects`` unless ``read_all`` is set.
    """
    matched = 0
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=cfg.bucket, Prefix=cfg.prefix):
        for obj in page.get("Contents") or []:
            if not _wanted(obj.get("Key", ""), int(obj.get("Size") or 0), cfg):
                continue
            yield obj
            matched += 1
            if not cfg.read_all and matched >= cfg.max_objects:
                log.warning("S3: reached max_objects=%d under s3://%s/%s — remaining objects not read",
                            cfg.max_objects, cfg.bucket, cfg.prefix)
                return


def _title_from_key(key: str) -> str:
    """'docs/getting-started_guide.md' → 'getting started guide'."""
    stem = key.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return " ".join(stem.replace("_", " ").replace("-", " ").split()) or key


def _tidy(text: str) -> str:
    """Collapse runs of spaces within each paragraph; keep blank-line paragraph breaks."""
    paragraphs = (" ".join(p.split()) for p in re.split(r"\n\s*\n", text))
    return "\n\n".join(p for p in paragraphs if p)


def _text_records(title: str, text: str, max_chars: int) -> list[dict]:
    """One record for an object's extracted text, or none when it has no text."""
    content = _tidy(text)[:max_chars].strip()
    return [{"title": title, "content": content}] if content else []


def _pdf_text(body: bytes) -> tuple[str, str]:
    """Return ``(title, text)`` for a PDF. Raises ValueError for one that cannot be read."""
    # Lazy import: only installations that actually index PDFs pay for it.
    from pypdf import PdfReader  # type: ignore[import]

    reader = PdfReader(io.BytesIO(body))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("PDF is password-protected")
    text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
    title = str((reader.metadata.title if reader.metadata else "") or "")
    return title.strip(), text


def _docx_text(body: bytes) -> tuple[str, str]:
    """Return ``(title, text)`` for a Word .docx: paragraphs, then table cells."""
    import docx  # type: ignore[import]  # python-docx, lazy for the same reason as pypdf

    document = docx.Document(io.BytesIO(body))
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:              # one paragraph per row, cells side by side
            parts.append(" ".join(c.text.strip() for c in row.cells if c.text.strip()))
    title = str(document.core_properties.title or "")
    return title.strip(), "\n\n".join(p for p in parts if p and p.strip())


def _records_from_json(data: Any, cfg: S3ConnectorConfig) -> list[dict]:
    if isinstance(data, list):
        return [i for i in data if isinstance(i, dict)]
    if isinstance(data, dict):
        if cfg.root_key:
            raw = data.get(cfg.root_key)
            return [i for i in raw if isinstance(i, dict)] if isinstance(raw, list) else []
        # auto-detect: first non-empty list of dicts, else the dict is one record
        for v in data.values():
            if isinstance(v, list) and v and all(isinstance(i, dict) for i in v):
                return list(v)
        return [data]
    return []


def _parse_object(key: str, body: bytes, cfg: S3ConnectorConfig,
                  max_chars: int = DEFAULT_MAX_CONTENT_CHARS) -> list[dict]:
    """Parse one object's bytes into zero or more raw record dicts."""
    lower = key.lower()

    # Binary formats first — they must not go through the text decode below.
    if lower.endswith(_PDF_EXTS):
        title, text = _pdf_text(body)
        return _text_records(title or _title_from_key(key), text, max_chars)
    if lower.endswith(_DOCX_EXTS):
        title, text = _docx_text(body)
        return _text_records(title or _title_from_key(key), text, max_chars)

    # utf-8-sig strips the BOM that Excel adds to exported CSV/JSON.
    text = body.decode("utf-8-sig")

    if lower.endswith(_JSON_EXTS):
        return _records_from_json(json.loads(text), cfg)

    if lower.endswith(_JSONL_EXTS):
        records = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            if isinstance(item, dict):
                records.append(item)
        return records

    if lower.endswith(_CSV_EXTS):
        delimiter = "\t" if lower.endswith(".tsv") else ","
        rows = csv.DictReader(io.StringIO(text), delimiter=delimiter)
        records = []
        for row in rows:
            # DictReader files surplus cells under the None key — drop them.
            rec = {str(k).strip(): (v or "").strip() for k, v in row.items() if k is not None}
            if any(rec.values()):
                records.append(rec)
        return records

    if lower.endswith(_HTML_EXTS):
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(text, "lxml")
        title = soup.title.get_text(strip=True) if soup.title else ""
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        # Body only — <head> text (the <title>) would otherwise be repeated in content.
        return _text_records(title or _title_from_key(key),
                             (soup.body or soup).get_text(separator="\n\n", strip=True), max_chars)

    # .txt / .md
    return _text_records(_title_from_key(key), text, max_chars)


def _iter_items(cfg: S3ConnectorConfig, credentials: dict[str, str] | None = None,
                max_chars: int = DEFAULT_MAX_CONTENT_CHARS) -> Iterator[dict]:
    """
    Synchronous generator: list, download and parse, yielding one raw record at a time.

    Each record carries ``s3_key`` and ``s3_last_modified`` so documents can be
    traced (and filtered) by their source object, plus a stable ``id`` when the
    record does not supply one.  Blocking (boto3) — always driven from a worker thread.
    """
    try:
        client = _client(cfg, credentials)
        objects = _iter_objects(client, cfg)
        obj = next(objects, None)
    except Exception as exc:
        raise _friendly_error(exc, cfg) from exc

    while obj is not None:
        key = obj["Key"]
        try:
            body = client.get_object(Bucket=cfg.bucket, Key=key)["Body"].read()
        except Exception as exc:
            raise _friendly_error(exc, cfg) from exc
        try:
            records = _parse_object(key, body, cfg, max_chars)
        except Exception as exc:  # noqa: BLE001 — any parse failure means "skip this file"
            log.warning("S3: skipping s3://%s/%s — could not parse: %s", cfg.bucket, key, exc)
            records = []
        else:
            if not records:
                log.info("S3: no indexable content in s3://%s/%s", cfg.bucket, key)

        modified = obj.get("LastModified")
        modified_str = modified.isoformat() if hasattr(modified, "isoformat") else str(modified or "")
        for idx, rec in enumerate(records):
            rec["s3_key"] = key
            rec["s3_last_modified"] = modified_str
            # Stable id: the configured id field first, then the record's own id,
            # then its position in its object — so re-ingesting upserts rather than duplicates.
            rec["id"] = _record_id(rec, cfg.id_field, f"{cfg.bucket}/{key}#{idx}")
            yield rec

        try:
            obj = next(objects, None)   # may fetch the next listing page
        except Exception as exc:
            raise _friendly_error(exc, cfg) from exc


def _iter_batches(cfg: S3ConnectorConfig, credentials: dict[str, str] | None,
                  batch_size: int, max_chars: int) -> Iterator[list[dict]]:
    batch: list[dict] = []
    for item in _iter_items(cfg, credentials, max_chars):
        batch.append(item)
        if len(batch) >= batch_size:
            yield batch
            batch = []
    if batch:
        yield batch


def _record_id(rec: dict, id_field: str, position: str) -> str:
    """The record's id: ``id_field`` wins over ``id``; a hash of ``position`` if neither is set."""
    for field in (id_field, "id"):
        value = rec.get(field)
        if value not in (None, ""):
            return str(value)
    return hashlib.md5(position.encode()).hexdigest()[:16]


def _doc_from_item(item: dict, cfg: S3ConnectorConfig) -> dict | None:
    """Apply the id/title/content/url shortcuts; None when there is nothing to index."""
    # Fall back to the standard names so text/HTML objects (which always produce
    # ``title``/``content``) still map when the shortcuts point at custom columns.
    title = str(item.get(cfg.title_field) or item.get("title") or "")
    content = str(item.get(cfg.content_field) or item.get("content") or "")
    if not title and not content:
        return None
    url = str(item.get(cfg.url_field) or item.get("url") or "")
    doc: dict = {
        "id":          hashlib.md5(str(item["id"]).encode()).hexdigest()[:16],
        "title":       title or content[:80],
        "content":     content or title,
        "url":         url or f"s3://{cfg.bucket}/{item['s3_key']}",
        "source_type": "s3",
        "indexed_at":  int(time.time()),
    }
    skip = {cfg.id_field, cfg.title_field, cfg.content_field, cfg.url_field,
            "id", "title", "content", "url", "source_type", "indexed_at"}
    for k, v in item.items():
        if k not in skip:
            doc[k] = v
    return doc


def to_docs(items: list[dict], cfg: S3ConnectorConfig) -> list[dict]:
    """Apply the field shortcuts to raw records, dropping any with nothing to index."""
    docs = [_doc_from_item(item, cfg) for item in items]
    return [d for d in docs if d]


async def fetch_batches(
    cfg: S3ConnectorConfig,
    on_batch: Callable[[list[dict]], Awaitable[None]],
    batch_size: int = 500,
    credentials: dict[str, str] | None = None,
    max_content_chars: int | None = None,
) -> int:
    """
    Stream raw records to ``on_batch`` in lists of up to ``batch_size``.

    Objects are downloaded and parsed in a worker thread, one batch at a time,
    so memory holds roughly one batch (plus the object being parsed) regardless
    of how many objects match.  Calls to ``on_batch`` never overlap.

    Returns the number of records delivered.

    Raises:
        RuntimeError: AWS credentials are missing, rejected or expired.
        PermissionError: the AWS identity cannot list or read the bucket.
        ValueError: the bucket does not exist or is in a different region.
    """
    batches = _iter_batches(cfg, credentials, batch_size, max_content_chars or DEFAULT_MAX_CONTENT_CHARS)
    delivered = 0
    while True:
        # next() with a default so exhaustion is a value, not a StopIteration
        # crossing the thread boundary.
        batch = await asyncio.to_thread(next, batches, None)
        if batch is None:
            return delivered
        delivered += len(batch)
        await on_batch(batch)


async def fetch_raw_items(cfg: S3ConnectorConfig, credentials: dict[str, str] | None = None) -> list[dict]:
    """Return every raw record dict (plus s3 provenance fields) without ISP field mapping."""
    return await asyncio.to_thread(lambda: list(_iter_items(cfg, credentials)))


async def fetch_and_parse(cfg: S3ConnectorConfig, credentials: dict[str, str] | None = None) -> list[dict]:
    """Return ISP-normalised document dicts for every record under the bucket/prefix."""
    return to_docs(await fetch_raw_items(cfg, credentials), cfg)
