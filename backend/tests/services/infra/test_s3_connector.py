# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

import datetime as dt
import io
import json

import pytest

from isp.models import ConnectorAdd, S3ConnectorConfig, S3_CREDENTIAL_FIELDS
from isp.services.infra import s3_connector as s3c

BUCKET = "test-bucket"
MODIFIED = dt.datetime(2026, 1, 2, 3, 4, 5, tzinfo=dt.timezone.utc)


class FakeClientError(Exception):
    """Same shape as botocore.exceptions.ClientError (``.response['Error']['Code']``)."""

    def __init__(self, code):
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class NoCredentialsError(Exception):
    """Same class name as botocore's — the connector matches on the name."""


class FakeS3:
    """
    Stand-in for a boto3 S3 client backed by a dict of key → body.

    Lists in key order, ``page_size`` keys per page, honouring Prefix — enough to
    exercise the connector's pagination and filtering without the network.
    """

    def __init__(self, objects, page_size=2, list_error=None, get_error=None, sizes=None):
        self.objects = {k: (v if isinstance(v, bytes) else v.encode()) for k, v in objects.items()}
        self.page_size = page_size
        self.list_error = list_error
        self.get_error = get_error
        self.sizes = sizes or {}
        self.list_calls: list[dict] = []
        self.gets: list[str] = []

    def get_paginator(self, name):
        assert name == "list_objects_v2"
        return self

    def paginate(self, **kwargs):
        self.list_calls.append(kwargs)
        if self.list_error:
            raise self.list_error
        assert kwargs["Bucket"] == BUCKET
        keys = sorted(k for k in self.objects if k.startswith(kwargs.get("Prefix", "")))
        for i in range(0, len(keys), self.page_size):
            yield {"Contents": [
                {"Key": k, "Size": self.sizes.get(k, len(self.objects[k])), "LastModified": MODIFIED}
                for k in keys[i:i + self.page_size]
            ]}
        if not keys:
            yield {}  # S3 omits "Contents" entirely for an empty listing

    def get_object(self, Bucket, Key):
        assert Bucket == BUCKET
        self.gets.append(Key)
        if self.get_error:
            raise self.get_error
        return {"Body": io.BytesIO(self.objects[Key])}


def _use(monkeypatch, fake):
    monkeypatch.setattr(s3c, "_client", lambda cfg, credentials=None: fake)
    return fake


def _cfg(**kw):
    return S3ConnectorConfig(bucket=BUCKET, **kw)


# ── Listing: pagination, filters, caps ───────────────────────────────────────

async def test_reads_every_page_under_the_prefix(monkeypatch):
    objs = {f"data/{i}.json": json.dumps([{"id": i, "title": f"T{i}"}]) for i in range(5)}
    objs["other/9.json"] = json.dumps([{"id": 9, "title": "outside prefix"}])
    fake = _use(monkeypatch, FakeS3(objs, page_size=2))

    items = await s3c.fetch_raw_items(_cfg(prefix="data/"))

    assert [i["title"] for i in items] == ["T0", "T1", "T2", "T3", "T4"]
    assert fake.list_calls == [{"Bucket": BUCKET, "Prefix": "data/"}]


async def test_skips_folders_empty_and_unsupported_objects(monkeypatch):
    fake = _use(monkeypatch, FakeS3({
        "data/": "",                       # console "folder" placeholder
        "data/empty.json": "",
        "data/photo.png": "\x89PNG",
        "data/backup.zip": "PK",
        "data/legacy.doc": "old word format",
        "data/ok.JSON": '[{"title": "kept"}]',   # extension match is case-insensitive
    }))

    items = await s3c.fetch_raw_items(_cfg())

    assert [i["title"] for i in items] == ["kept"]
    assert fake.gets == ["data/ok.JSON"]   # nothing else was downloaded


async def test_include_and_exclude_patterns(monkeypatch):
    fake = _use(monkeypatch, FakeS3({
        "products/a.json": '[{"title": "a"}]',
        "products/archive/b.json": '[{"title": "b"}]',
        "orders/c.json": '[{"title": "c"}]',
    }))

    items = await s3c.fetch_raw_items(_cfg(include_patterns=["products/"], exclude_patterns=["/archive/"]))

    assert [i["title"] for i in items] == ["a"]
    assert fake.gets == ["products/a.json"]


async def test_max_objects_caps_downloads(monkeypatch):
    objs = {f"{i:02d}.json": json.dumps([{"title": f"T{i}"}]) for i in range(10)}
    fake = _use(monkeypatch, FakeS3(objs, page_size=3))

    items = await s3c.fetch_raw_items(_cfg(max_objects=4))

    assert len(items) == 4
    assert fake.gets == ["00.json", "01.json", "02.json", "03.json"]


async def test_oversized_objects_are_not_downloaded(monkeypatch):
    fake = _use(monkeypatch, FakeS3(
        {"big.json": '[{"title": "big"}]', "small.json": '[{"title": "small"}]'},
        sizes={"big.json": 2 * 1024 * 1024 + 1},
    ))

    items = await s3c.fetch_raw_items(_cfg(max_object_mb=2))

    assert [i["title"] for i in items] == ["small"]
    assert fake.gets == ["small.json"]


async def test_empty_bucket_returns_no_items(monkeypatch):
    _use(monkeypatch, FakeS3({}))
    assert await s3c.fetch_and_parse(_cfg()) == []


# ── Parsing: one test per format ─────────────────────────────────────────────

@pytest.mark.parametrize("body, root_key, expected", [
    ('[{"title": "a"}, "junk", {"title": "b"}]', "", ["a", "b"]),          # bare array
    ('{"count": 2, "items": [{"title": "a"}, {"title": "b"}]}', "", ["a", "b"]),  # auto-detected array
    ('{"old": [{"title": "x"}], "new": [{"title": "a"}]}', "new", ["a"]),  # root_key pins the array
    ('{"title": "solo", "tags": ["x", "y"]}', "", ["solo"]),               # single record dict
    ('{"items": [{"title": "a"}]}', "missing", []),                        # root_key absent
])
async def test_json_shapes(monkeypatch, body, root_key, expected):
    _use(monkeypatch, FakeS3({"f.json": body}))
    items = await s3c.fetch_raw_items(_cfg(root_key=root_key))
    assert [i["title"] for i in items] == expected


async def test_jsonl_one_record_per_line(monkeypatch):
    _use(monkeypatch, FakeS3({"f.jsonl": '{"title": "a"}\n\n{"title": "b"}\n', "g.ndjson": '{"title": "c"}'}))
    items = await s3c.fetch_raw_items(_cfg())
    assert [i["title"] for i in items] == ["a", "b", "c"]


async def test_csv_and_tsv_rows(monkeypatch):
    _use(monkeypatch, FakeS3({
        # BOM + a blank row + a row with a surplus cell
        "a.csv": "﻿sku,name,price\nA1, Widget ,9.99\n,,\nA2,Gadget,19.99,extra\n",
        "b.tsv": "sku\tname\nB1\tGizmo\n",
    }))

    items = await s3c.fetch_raw_items(_cfg())

    assert [(i["sku"], i["name"]) for i in items] == [("A1", "Widget"), ("A2", "Gadget"), ("B1", "Gizmo")]
    assert items[0]["price"] == "9.99"
    assert None not in items[1]            # surplus cell dropped, not stored under None


async def test_text_and_markdown_become_one_document(monkeypatch):
    _use(monkeypatch, FakeS3({"docs/getting-started_guide.md": "# Hello\n\nSome   body text.\n"}))

    docs = await s3c.fetch_and_parse(_cfg())

    assert len(docs) == 1
    assert docs[0]["title"] == "getting started guide"
    assert docs[0]["content"] == "# Hello\n\nSome body text."    # paragraphs kept for chunking
    assert docs[0]["url"] == f"s3://{BUCKET}/docs/getting-started_guide.md"


async def test_html_text_is_extracted(monkeypatch):
    html = ("<html><head><title>Returns policy</title><style>p{color:red}</style></head>"
            "<body><nav>Home</nav><main><p>Return within 30 days.</p></main>"
            "<script>track()</script><footer>(c)</footer></body></html>")
    _use(monkeypatch, FakeS3({"help/returns.html": html}))

    docs = await s3c.fetch_and_parse(_cfg())

    assert docs[0]["title"] == "Returns policy"
    assert docs[0]["content"] == "Return within 30 days."


# ── Full text: one document per file, chunked later by the index ─────────────

async def test_long_text_stays_one_document_with_paragraphs(monkeypatch):
    paragraphs = [" ".join(f"Sentence {p}.{i} has some words in it." for i in range(40)) for p in range(10)]
    text = "\n\n".join(paragraphs)                    # ~16k chars, 10 paragraphs
    _use(monkeypatch, FakeS3({"docs/big-report.txt": text}))

    docs = await s3c.fetch_and_parse(_cfg())

    assert len(docs) == 1                                # chunking is the index's job (chunking.py)
    assert docs[0]["title"] == "big report"
    assert docs[0]["content"] == text                    # nothing lost, paragraph breaks kept


async def test_text_is_capped_at_max_content_chars(monkeypatch):
    _use(monkeypatch, FakeS3({"a.txt": "word " * 5000}))
    seen: list[dict] = []

    async def on_batch(batch):
        seen.extend(batch)

    await s3c.fetch_batches(_cfg(), on_batch, max_content_chars=1000)

    assert len(seen) == 1 and len(seen[0]["content"]) <= 1000


async def test_short_text_stays_one_plain_document(monkeypatch):
    _use(monkeypatch, FakeS3({"note.txt": "short note"}))
    doc = (await s3c.fetch_and_parse(_cfg()))[0]
    assert doc["title"] == "note" and doc["content"] == "short note"


def test_tidy_collapses_spaces_but_keeps_paragraphs():
    assert s3c._tidy("a   b\n c\n\n\n  d\t e  ") == "a b c\n\nd e"
    assert s3c._tidy("   ") == ""


# ── PDF and Word ─────────────────────────────────────────────────────────────

def _make_pdf(pages: list[str]) -> bytes:
    """Build a minimal text PDF (one string per page) without a PDF-writing dependency."""
    objs: list[bytes] = []
    n_pages = len(pages)
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n_pages))
    font_id = 3 + 2 * n_pages
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode())
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R "
                    f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode())
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = b"%PDF-1.4\n"
    offsets = []
    for num, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{num} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def _make_docx(title: str, paragraphs: list[str], table: list[list[str]] | None = None) -> bytes:
    import docx

    document = docx.Document()
    document.core_properties.title = title
    for text in paragraphs:
        document.add_paragraph(text)
    if table:
        t = document.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, cell in enumerate(row):
                t.cell(r, c).text = cell
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


async def test_pdf_text_from_every_page(monkeypatch):
    _use(monkeypatch, FakeS3({"manuals/user_guide.PDF": _make_pdf(["Install the widget", "Then restart it"])}))

    docs = await s3c.fetch_and_parse(_cfg())

    assert len(docs) == 1
    assert docs[0]["title"] == "user guide"            # no PDF metadata title → file name
    assert "Install the widget" in docs[0]["content"] and "Then restart it" in docs[0]["content"]
    assert docs[0]["url"] == f"s3://{BUCKET}/manuals/user_guide.PDF"


async def test_docx_paragraphs_tables_and_title(monkeypatch):
    body = _make_docx("Returns Policy", ["Return within 30 days.", "", "Keep your receipt."],
                      table=[["Region", "Window"], ["EU", "14 days"]])
    _use(monkeypatch, FakeS3({"policies/returns-v2.docx": body}))

    doc = (await s3c.fetch_and_parse(_cfg()))[0]

    assert doc["title"] == "Returns Policy"            # document property beats the file name
    assert doc["content"] == "Return within 30 days.\n\nKeep your receipt.\n\nRegion Window\n\nEU 14 days"


async def test_corrupt_or_textless_binary_files_are_skipped(monkeypatch):
    fake = _use(monkeypatch, FakeS3({
        "a_corrupt.pdf": b"%PDF-1.4 this is not really a pdf",
        "b_corrupt.docx": b"PK not a real zip",
        "c_scanned.pdf": _make_pdf([""]),              # valid PDF with no text layer
        "d_good.pdf": _make_pdf(["Readable text"]),
    }))

    docs = await s3c.fetch_and_parse(_cfg())

    assert [d["s3_key"] for d in docs] == ["d_good.pdf"]
    assert len(fake.gets) == 4                          # all were tried; three yielded nothing


# ── Read all + streaming batches ─────────────────────────────────────────────

async def test_read_all_ignores_max_objects(monkeypatch):
    objs = {f"{i:03d}.json": json.dumps([{"title": f"T{i}"}]) for i in range(25)}
    fake = _use(monkeypatch, FakeS3(objs, page_size=10))

    capped = await s3c.fetch_raw_items(_cfg(max_objects=5))
    everything = await s3c.fetch_raw_items(_cfg(max_objects=5, read_all=True))

    assert len(capped) == 5 and len(everything) == 25
    assert len(fake.gets) == 30


async def test_read_all_still_applies_filters_and_size_limit(monkeypatch):
    _use(monkeypatch, FakeS3(
        {"keep/a.json": '[{"title": "a"}]', "skip/b.json": '[{"title": "b"}]',
         "keep/huge.json": '[{"title": "huge"}]', "keep/c.png": "x"},
        sizes={"keep/huge.json": 60 * 1024 * 1024},
    ))
    items = await s3c.fetch_raw_items(_cfg(read_all=True, exclude_patterns=["skip/"]))
    assert [i["title"] for i in items] == ["a"]


async def test_fetch_batches_streams_in_order_without_reading_ahead(monkeypatch):
    objs = {f"{i:02d}.json": json.dumps([{"title": f"T{i}"}]) for i in range(7)}
    fake = _use(monkeypatch, FakeS3(objs, page_size=2))
    seen: list[tuple[list[str], int]] = []

    async def on_batch(batch):
        # How many objects had been downloaded by the time this batch arrived.
        seen.append(([i["title"] for i in batch], len(fake.gets)))

    delivered = await s3c.fetch_batches(_cfg(read_all=True), on_batch, batch_size=3)

    assert delivered == 7
    assert [titles for titles, _ in seen] == [["T0", "T1", "T2"], ["T3", "T4", "T5"], ["T6"]]
    # Lazy: the first batch arrives after 3 downloads, not after all 7.
    assert [gets for _, gets in seen] == [3, 6, 7]


async def test_fetch_batches_error_mid_listing_is_actionable(monkeypatch):
    class ExpiringS3(FakeS3):
        def paginate(self, **kwargs):
            pages = list(super().paginate(**kwargs))
            yield pages[0]
            raise FakeClientError("ExpiredToken")      # token expires between listing pages

    objs = {f"{i}.json": json.dumps([{"title": f"T{i}"}]) for i in range(4)}
    _use(monkeypatch, ExpiringS3(objs, page_size=2))
    got = []

    async def on_batch(batch):
        got.extend(batch)

    with pytest.raises(RuntimeError, match="session token has expired"):
        await s3c.fetch_batches(_cfg(read_all=True), on_batch, batch_size=1)
    assert len(got) == 2                                # first page was delivered before the failure


async def test_fetch_batches_callback_error_stops_the_run(monkeypatch):
    objs = {f"{i}.json": json.dumps([{"title": f"T{i}"}]) for i in range(6)}
    fake = _use(monkeypatch, FakeS3(objs))

    async def on_batch(batch):
        raise ValueError("embedding failed")

    with pytest.raises(ValueError, match="embedding failed"):
        await s3c.fetch_batches(_cfg(read_all=True), on_batch, batch_size=2)
    assert len(fake.gets) == 2                          # nothing further was downloaded


async def test_unparseable_object_is_skipped_not_fatal(monkeypatch):
    _use(monkeypatch, FakeS3({
        "a_bad.json": "{not json",
        "b_binary.txt": b"\xff\xfe\x00bad",
        "c_good.json": '[{"title": "good"}]',
    }))
    items = await s3c.fetch_raw_items(_cfg())
    assert [i["title"] for i in items] == ["good"]


# ── Document shape: ids, provenance, field shortcuts ─────────────────────────

async def test_provenance_fields_are_stamped(monkeypatch):
    _use(monkeypatch, FakeS3({"data/a.json": '[{"title": "a"}]'}))

    raw = (await s3c.fetch_raw_items(_cfg()))[0]
    doc = (await s3c.fetch_and_parse(_cfg()))[0]

    for d in (raw, doc):
        assert d["s3_key"] == "data/a.json"
        assert d["s3_last_modified"] == "2026-01-02T03:04:05+00:00"
    assert doc["source_type"] == "s3"


async def test_ids_are_stable_and_unique_without_an_id_field(monkeypatch):
    objs = {"a.json": '[{"title": "x"}, {"title": "y"}]', "b.json": '[{"title": "x"}]'}
    _use(monkeypatch, FakeS3(objs))
    first = [d["id"] for d in await s3c.fetch_and_parse(_cfg())]
    _use(monkeypatch, FakeS3(objs))
    second = [d["id"] for d in await s3c.fetch_and_parse(_cfg())]

    assert first == second                 # re-ingest upserts instead of duplicating
    assert len(set(first)) == 3            # same title in two objects stays two docs


async def test_record_id_field_drives_the_document_id(monkeypatch):
    # The same SKU in two objects is the same document — last one wins on upsert.
    _use(monkeypatch, FakeS3({
        "a.csv": "sku,name\nA1,Widget\n",
        "b.csv": "sku,name\nA1,Widget v2\n",
    }))

    docs = await s3c.fetch_and_parse(_cfg(id_field="sku", title_field="name"))

    assert docs[0]["id"] == docs[1]["id"]
    assert [d["title"] for d in docs] == ["Widget", "Widget v2"]


async def test_configured_id_field_wins_over_a_shared_id(monkeypatch):
    # Two products both carry id 1 but have different SKUs: id_field="sku" keeps them apart.
    _use(monkeypatch, FakeS3({"a.json": '[{"id": 1, "sku": "A1", "name": "x"}, '
                                        '{"id": 1, "sku": "B2", "name": "y"}]'}))

    docs = await s3c.fetch_and_parse(_cfg(id_field="sku", title_field="name"))

    assert len({d["id"] for d in docs}) == 2


def test_record_id_falls_back_to_id_then_position():
    assert s3c._record_id({"sku": "A1", "id": 1}, "sku", "b/k#0") == "A1"
    assert s3c._record_id({"sku": "", "id": 7}, "sku", "b/k#0") == "7"
    assert s3c._record_id({}, "sku", "b/k#0") == s3c._record_id({}, "sku", "b/k#0")
    assert s3c._record_id({}, "sku", "b/k#0") != s3c._record_id({}, "sku", "b/k#1")


async def test_field_shortcuts_and_extra_fields(monkeypatch):
    _use(monkeypatch, FakeS3({"p.json": json.dumps([{
        "sku": "A1", "name": "Widget", "desc": "A fine widget", "link": "https://shop.test/a1",
        "brand": "Acme", "price": 9.99,
    }])}))

    doc = (await s3c.fetch_and_parse(_cfg(
        id_field="sku", title_field="name", content_field="desc", url_field="link")))[0]

    assert doc["title"] == "Widget"
    assert doc["content"] == "A fine widget"
    assert doc["url"] == "https://shop.test/a1"       # record url beats the s3:// fallback
    assert doc["brand"] == "Acme" and doc["price"] == 9.99
    assert not {"name", "desc", "link", "sku"} & doc.keys()   # mapped source fields not duplicated


async def test_records_without_title_or_content_are_dropped(monkeypatch):
    _use(monkeypatch, FakeS3({"p.json": '[{"brand": "Acme"}, {"title": "kept"}]'}))
    docs = await s3c.fetch_and_parse(_cfg())
    assert [d["title"] for d in docs] == ["kept"]


# ── Errors ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("error, exc_type, fragment", [
    (FakeClientError("NoSuchBucket"), ValueError, "was not found"),
    (FakeClientError("AccessDenied"), PermissionError, "s3:ListBucket"),
    (FakeClientError("ExpiredToken"), RuntimeError, "session token has expired"),
    (FakeClientError("InvalidAccessKeyId"), RuntimeError, "rejected the credentials"),
    (FakeClientError("PermanentRedirect"), ValueError, "different region"),
    (NoCredentialsError(), RuntimeError, "No AWS credentials"),
])
async def test_listing_errors_are_actionable(monkeypatch, error, exc_type, fragment):
    _use(monkeypatch, FakeS3({}, list_error=error))
    with pytest.raises(exc_type, match=fragment):
        await s3c.fetch_raw_items(_cfg(prefix="data/"))


async def test_get_object_access_denied_is_actionable(monkeypatch):
    # ListBucket allowed but GetObject denied — a common half-configured policy.
    _use(monkeypatch, FakeS3({"a.json": "[]"}, get_error=FakeClientError("AccessDenied")))
    with pytest.raises(PermissionError, match="s3:GetObject"):
        await s3c.fetch_raw_items(_cfg())


async def test_unknown_errors_pass_through_unchanged(monkeypatch):
    boom = ConnectionError("network down")
    _use(monkeypatch, FakeS3({}, list_error=boom))
    with pytest.raises(ConnectionError, match="network down"):
        await s3c.fetch_raw_items(_cfg())


# ── Client construction and config model ─────────────────────────────────────

def _capture_boto_client(monkeypatch):
    import boto3

    calls = []
    monkeypatch.setattr(boto3, "client", lambda *a, **kw: calls.append((a, kw)))
    return calls


def test_client_region_and_endpoint_resolution(monkeypatch):
    calls = _capture_boto_client(monkeypatch)
    monkeypatch.setenv("AWS_REGION", "eu-west-1")

    s3c._client(_cfg())
    s3c._client(_cfg(region="ap-south-1", endpoint_url="http://localhost:9000"))

    assert calls[0] == (("s3",), {"region_name": "eu-west-1", "endpoint_url": None})
    assert calls[1] == (("s3",), {"region_name": "ap-south-1", "endpoint_url": "http://localhost:9000"})


def test_client_without_credentials_uses_the_default_chain(monkeypatch):
    calls = _capture_boto_client(monkeypatch)

    s3c._client(_cfg())
    s3c._client(_cfg(), {})
    s3c._client(_cfg(), {"access_key_id": "AKIAEXAMPLE"})   # incomplete pair is ignored

    # No credential arguments at all — boto3 resolves env vars / IAM role itself.
    assert all(not [k for k in kw if k.startswith("aws_")] for _, kw in calls)


def test_client_passes_per_run_credentials(monkeypatch):
    calls = _capture_boto_client(monkeypatch)

    s3c._client(_cfg(), {"access_key_id": "AKIAEXAMPLE", "secret_access_key": "s3cr3t"})
    s3c._client(_cfg(), {"access_key_id": "ASIAEXAMPLE", "secret_access_key": "s3cr3t", "session_token": "tok"})

    assert calls[0][1]["aws_access_key_id"] == "AKIAEXAMPLE"
    assert calls[0][1]["aws_secret_access_key"] == "s3cr3t"
    assert "aws_session_token" not in calls[0][1]          # long-lived key: no token
    assert calls[1][1]["aws_session_token"] == "tok"


async def test_fetch_hands_credentials_to_the_client(monkeypatch):
    seen = []
    fake = FakeS3({"a.json": '[{"title": "a"}]'})
    monkeypatch.setattr(s3c, "_client", lambda cfg, credentials=None: (seen.append(credentials), fake)[1])
    creds = {"access_key_id": "AKIAEXAMPLE", "secret_access_key": "s3cr3t"}

    await s3c.fetch_raw_items(_cfg(), creds)
    await s3c.fetch_and_parse(_cfg(), creds)
    await s3c.fetch_and_parse(_cfg())

    assert seen == [creds, creds, None]


def test_config_discriminates_and_defaults():
    added = ConnectorAdd(config={"type": "s3", "bucket": "b"})
    assert isinstance(added.config, S3ConnectorConfig)
    # A record saved before a future field is added must still load.
    assert S3ConnectorConfig(**{"bucket": "b"}).max_objects == 1000


def test_config_rejects_empty_bucket_and_bad_limits():
    with pytest.raises(ValueError):
        S3ConnectorConfig(bucket="")
    with pytest.raises(ValueError):
        S3ConnectorConfig(bucket="b", max_objects=0)


# ── Per-run credentials: accepted, validated, never persisted ────────────────

def test_credentials_must_be_a_complete_pair():
    with pytest.raises(ValueError, match="provided together"):
        _cfg(access_key_id="AKIAEXAMPLE")
    with pytest.raises(ValueError, match="provided together"):
        _cfg(secret_access_key="s3cr3t")
    with pytest.raises(ValueError, match="session_token requires"):
        _cfg(session_token="tok")
    _cfg(access_key_id="AKIAEXAMPLE", secret_access_key="s3cr3t")                       # ok
    _cfg(access_key_id="ASIAEXAMPLE", secret_access_key="s3cr3t", session_token="tok")  # ok


def test_credentials_are_hidden_from_repr():
    cfg = _cfg(access_key_id="AKIAEXAMPLE", secret_access_key="s3cr3t-value", session_token="tok-value")
    for secret in ("AKIAEXAMPLE", "s3cr3t-value", "tok-value"):
        assert secret not in repr(cfg) and secret not in str(cfg)


def test_router_strips_credentials_before_persisting():
    from isp.routers.s3_ingest import pop_credentials as _pop_s3_credentials

    cfg = _cfg(prefix="p/", access_key_id="ASIAEXAMPLE", secret_access_key="s3cr3t", session_token="tok")
    to_persist = {"type": "s3", **cfg.model_dump()}

    creds = _pop_s3_credentials(to_persist)

    assert creds == {"access_key_id": "ASIAEXAMPLE", "secret_access_key": "s3cr3t", "session_token": "tok"}
    assert not set(S3_CREDENTIAL_FIELDS) & to_persist.keys()
    assert "s3cr3t" not in json.dumps(to_persist) and "tok" not in json.dumps(to_persist).replace("token", "")
    # What was persisted still loads, and reports no credentials.
    assert _pop_s3_credentials({"type": "s3", **S3ConnectorConfig(**{k: v for k, v in to_persist.items() if k != "type"}).model_dump()}) == {}


def test_every_credential_field_is_covered_by_the_strip_list():
    # Guards against adding a secret-bearing field to the model without stripping it.
    suspicious = [f for f in S3ConnectorConfig.model_fields
                  if any(w in f for w in ("key_id", "secret", "token", "password"))]
    assert sorted(suspicious) == sorted(S3_CREDENTIAL_FIELDS)
