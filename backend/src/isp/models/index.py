# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Pydantic models for the index/source domain.

``RestConnectorConfig``, ``SitemapConnectorConfig``, ``GSheetConnectorConfig``,
``JsonFileConnectorConfig``, and ``S3ConnectorConfig`` are persisted as JSON in the ``connectors`` JSONB column — new fields must be
optional or have defaults.
``IndexMeta`` mirrors the ``indexes`` table 1-to-1; keep them in sync when
altering the schema.
"""
from __future__ import annotations
from typing import Literal, Optional, Union
from pydantic import BaseModel, Field, field_serializer, field_validator, model_validator

from isp.models.s3_endpoint import check_endpoint_url


class RestAuthConfig(BaseModel):
    """
    How the REST connector authenticates before fetching data.

    - ``none``: no extra auth (static ``headers`` still apply).
    - ``api_key``: send ``key_value`` as a header or query parameter named ``key_name``.
    - ``oauth2``: call ``token_url`` first, read the token from the response at
      ``token_field`` (dot path), and send it as ``{token_prefix} {token}`` in
      ``header_name`` on the data request. The token is cached until shortly
      before ``expires_in``.
    """
    type: Literal["none", "api_key", "oauth2"] = "none"

    # ── API key ──
    key_name: str = "X-API-Key"
    key_value: str = ""
    key_in: Literal["header", "query"] = "header"

    # ── OAuth 2.0 token request ──
    token_url: str = ""
    grant_type: Literal["client_credentials", "password", "refresh_token"] = "client_credentials"
    client_id: str = ""
    client_secret: str = ""
    username: str = ""
    password: str = ""
    refresh_token: str = ""
    scope: str = ""
    audience: str = ""
    client_auth: Literal["body", "basic"] = Field(
        default="body",
        description="Send client_id/client_secret in the form body or as an HTTP Basic header.",
    )
    body_format: Literal["form", "json"] = Field(
        default="form",
        description="Encoding of the token request body. OAuth 2.0 servers expect form; "
                    "some custom token APIs expect JSON.",
    )
    extra_params: dict[str, str] = Field(
        default_factory=dict, description="Additional fields sent in the token request body.")
    token_headers: dict[str, str] = Field(
        default_factory=dict, description="Additional headers sent on the token request.")
    token_field: str = Field(
        default="access_token", description="Dot path to the token in the token response.")
    token_prefix: str = "Bearer"
    header_name: str = "Authorization"


class RestConnectorConfig(BaseModel):
    """
    Configuration for a REST API data source connector.

    Stored in the ``connectors`` JSONB column so the Rebuild panel can
    pre-populate all fields without the user re-entering them.
    """
    type: Literal["rest"] = "rest"
    url: str
    method: str = "GET"
    headers: dict[str, str] = {}
    auth: Optional[RestAuthConfig] = Field(
        default=None,
        description="Optional authentication (API key or OAuth 2.0 token call). "
                    "None keeps the auth already saved on the connector.",
    )
    body: str = ""
    result_path: str = ""
    id_field: str = "id"
    title_field: str = "title"
    content_field: str = "content"
    url_field: str = "url"
    field_map: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Optional source→target field renames applied before indexing. "
            "Key = field name in the API response, value = field name to store in ISP. "
            "Use the special target names 'title', 'content', 'url', 'id' to override "
            "the core field shortcuts above. Any other target name is stored as an "
            "extra field on the document. Set a value to '' to drop that field entirely."
        ),
    )
    value_map: dict[str, dict[str, str]] = Field(
        default_factory=dict,
        description=(
            "Per-field value substitutions applied after field_map renames. "
            "Outer key = field name, inner key = raw value, inner value = replacement. "
            "Unmatched values pass through unchanged."
        ),
    )
    static_fields: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Static key-value pairs stamped onto every document at ingest time. "
            "Applied after field_map and value_map. Useful for injecting a category "
            "field when the source data does not include one."
        ),
    )
    pre_processor: str = Field(
        default="",
        description=(
            "Optional JavaScript that runs on the full raw API response before "
            "result_path extraction. Must define "
            "``function pre_process(response) { ... return response; }``. "
            "Use this to reshape non-standard response structures, cross-reference "
            "sibling arrays, or inject computed fields before per-item extensions run."
        ),
    )


class SitemapConnectorConfig(BaseModel):
    """Configuration for a sitemap-based crawler data source."""
    type: Literal["sitemap"] = "sitemap"
    url: str
    discovery: Literal["sitemap", "links", "single"] = Field(
        default="sitemap",
        description=(
            "How pages are found: 'sitemap' reads page URLs from the sitemap at url; "
            "'links' starts at url and follows links on the same host under its path; "
            "'single' indexes just the page at url. See services/infra/web_discovery.py."
        ),
    )
    max_depth: int = Field(
        default=5, ge=0, le=20,
        description="'links' discovery only: how many links away from the start URL to follow.",
    )
    max_pages: int = Field(default=50, ge=1, le=200_000)
    pages_per_worker: int = Field(
        default=1000, ge=1, le=200_000,
        description="Crawl workers scale with sitemap size: one worker per this many pages.",
    )
    max_workers: int = Field(
        default=8, ge=1, le=32,
        description="Ceiling on parallel crawl workers, to stay polite to the crawled site.",
    )
    content_selector: Optional[str] = ""
    include_patterns: list[str] = Field(default_factory=list, description="URL must contain at least one of these substrings. Empty list = no filter.")
    exclude_patterns: list[str] = Field(default_factory=list, description="URL must not contain any of these substrings. Empty list = no filter.")
    meta_fields: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Maps HTML meta tag names (e.g. 'article-author') to top-level ISP "
            "document field names (e.g. 'author').  Promoted fields are stored "
            "alongside title/content/url and become filterable in Typesense."
        ),
    )
    user_agent: Optional[str] = Field(default="", description="Override the default 'ISP-Crawler/1.0' User-Agent header sent with every crawl request. Use a browser UA string for sites that block automated crawlers.")
    static_fields: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Static key-value pairs stamped onto every document at ingest time. "
            "Applied after field_map and value_map. Useful for injecting a category "
            "field when the source data does not include one."
        ),
    )


class GSheetConnectorConfig(BaseModel):
    """
    Configuration for a Google Sheets data source connector.

    Credentials are loaded at ingest time from the ``GOOGLE_SERVICE_ACCOUNT_JSON``
    environment variable (JSON string) — they are never stored in the database.
    All fields other than ``spreadsheet_id`` have defaults so existing connector
    records stored in the JSONB column remain valid after future field additions.
    """
    type: Literal["gsheet"] = "gsheet"
    spreadsheet_id: str
    sheet_name: str = "Sheet1"
    id_column: str = ""
    title_column: str = ""
    content_column: str = ""
    url_column: str = ""
    field_map: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Optional column header → ISP field renames applied before indexing. "
            "Key = column header as it appears in the sheet, value = ISP field name to use. "
            "Set value to '' to drop a column entirely."
        ),
    )
    skip_empty_rows: bool = True
    header_row: int = Field(default=1, ge=1, description="1-based row index containing column headers.")
    static_fields: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Static key-value pairs stamped onto every document at ingest time. "
            "Applied after field_map and value_map. Useful for injecting a category "
            "field when the source data does not include one."
        ),
    )


class JsonFileConnectorConfig(BaseModel):
    """
    Configuration for a local or remote JSON file data source.

    The file may be a local path accessible inside the container (e.g.
    ``/data/products.json``) or an ``https://`` URL.  ``root_key`` is the
    top-level dict key whose value is the array of items; leave empty to
    auto-detect the first non-empty array value.
    """
    type: Literal["json_file"] = "json_file"
    path: str
    root_key: str = ""
    id_field: str = "id"
    title_field: str = "title"
    content_field: str = "content"
    url_field: str = "url"
    static_fields: dict[str, str] = Field(default_factory=dict)


class ShopifyConnectorConfig(BaseModel):
    """
    Configuration for a Shopify store (see services/infra/shopify/).

    Without ``access_token`` the store's public ``/products.json`` is read;
    with one, the GraphQL Admin API (custom app token with ``read_products``).
    The token is stored encrypted and never returned (services/infra/connector_secrets.py).
    """
    type: Literal["shopify"] = "shopify"
    store_url: str = Field(description="mystore.myshopify.com, or the storefront URL.")
    access_token: Optional[str] = Field(
        default=None,
        description="Admin API access token. Write-only: null keeps the saved token, \"\" removes it "
                    "(public storefront), a value replaces it. Stored encrypted, never returned.")
    api_version: str = Field(default="2026-10", pattern=r"^\d{4}-\d{2}$",
                             description="Admin API version (YYYY-MM).")
    max_products: int = Field(default=0, ge=0, le=200_000, description="0 = every product.")
    include_unavailable: bool = Field(default=True, description="Keep sold-out products.")
    include_drafts: bool = Field(default=False, description="Admin API only: also read draft/archived products.")
    static_fields: dict[str, str] = Field(default_factory=dict)


class S3ConnectorConfig(BaseModel):
    """
    Configuration for an AWS S3 bucket data source.

    Credentials are never stored in the database.  By default boto3's credential
    chain supplies them (IAM role on EC2/ECS, or ``AWS_ACCESS_KEY_ID`` /
    ``AWS_SECRET_ACCESS_KEY`` in the environment).  A request may instead carry
    ``access_key_id`` / ``secret_access_key`` / ``session_token``: those are used
    for that one ingest or rebuild and stripped before the config is persisted
    (see ``S3_CREDENTIAL_FIELDS``), so they must be supplied again on the next run.
    All fields other than ``bucket`` have defaults so existing connector records
    stored in the JSONB column remain valid after future field additions.
    """
    type: Literal["s3"] = "s3"
    bucket: str = Field(min_length=1)
    prefix: str = Field(default="", description="Only objects whose key starts with this prefix are read. Empty = whole bucket.")
    region: str = Field(default="", description="Bucket region. Empty = AWS_REGION env var, then boto3's default resolution.")
    endpoint_url: str = Field(default="", description="Custom S3 endpoint for S3-compatible stores (MinIO, LocalStack). Empty = AWS. "
                              "https://, or http:// for localhost / S3_TRUSTED_ENDPOINTS hosts (see models/s3_endpoint.py).")
    include_patterns: list[str] = Field(default_factory=list, description="Object key must contain at least one of these substrings. Empty list = no filter.")
    exclude_patterns: list[str] = Field(default_factory=list, description="Object key must not contain any of these substrings. Empty list = no filter.")
    max_objects: int = Field(default=1000, ge=1, le=100_000, description="Ceiling on the number of objects read in one ingest. Ignored when read_all is true.")
    read_all: bool = Field(default=False, description="Read every matching object under the prefix, ignoring max_objects.")
    max_object_mb: int = Field(default=50, ge=1, le=1024, description="Objects larger than this are skipped.")
    root_key: str = Field(default="", description="For JSON objects that are a dict: the key holding the record array. Empty = auto-detect.")
    id_field: str = "id"
    title_field: str = "title"
    content_field: str = "content"
    url_field: str = "url"
    static_fields: dict[str, str] = Field(default_factory=dict)
    # Per-run credentials — request-only, never persisted. repr=False keeps them
    # out of logs and tracebacks that print the model.
    access_key_id: str = Field(default="", repr=False)
    secret_access_key: str = Field(default="", repr=False)
    session_token: str = Field(default="", repr=False, description="Only for temporary (STS/SSO) credentials.")

    @field_validator("endpoint_url")
    @classmethod
    def _endpoint(cls, v: str) -> str:
        return check_endpoint_url(v)

    @model_validator(mode="after")
    def _credentials_complete(self) -> "S3ConnectorConfig":
        if bool(self.access_key_id) != bool(self.secret_access_key):
            raise ValueError("access_key_id and secret_access_key must be provided together")
        if self.session_token and not self.access_key_id:
            raise ValueError("session_token requires access_key_id and secret_access_key")
        return self


# Request-only fields of S3ConnectorConfig that must never reach the ``connectors`` column.
S3_CREDENTIAL_FIELDS = ("access_key_id", "secret_access_key", "session_token")


ConnectorConfig = Union[RestConnectorConfig, SitemapConnectorConfig, GSheetConnectorConfig, JsonFileConnectorConfig,
                        ShopifyConnectorConfig, S3ConnectorConfig]


class IndexCreate(BaseModel):
    """Request body for creating a new ISP index."""
    name: str = Field(min_length=1, max_length=80)
    description: str = ""
    embed_model: str = ""  # empty string means "use the global default at ingest time"
    intent_label: str = ""  # semantic category for intent detection
    slug: str = ""  # URL-friendly identifier; auto-generated from name if omitted


class ConnectorAdd(BaseModel):
    """Wraps a connector config for the add-connector endpoint."""
    config: Union[RestConnectorConfig, SitemapConnectorConfig, GSheetConnectorConfig, JsonFileConnectorConfig, S3ConnectorConfig] = Field(discriminator="type")


class IndexMeta(BaseModel):
    """
    Full metadata for one ISP source (one row in the ``indexes`` table).

    For ISP-managed sources ``collection_name`` is ``isp_{id}`` and all
    ``external_*`` fields are empty.  For external sources ``is_external=True``,
    ``collection_name`` is empty, and ``external_collection`` + ``external_filter``
    identify the Typesense collection and which documents belong to this source.
    """
    id: str
    name: str
    description: str
    created_at: str
    doc_count: int = 0
    last_ingested: Optional[str] = None
    status: str = "ready"
    connectors: list[dict] = []
    collection_name: str = ""
    is_external: bool = False
    external_collection: str = ""
    external_filter: str = ""
    external_query_by: str = "display"
    external_title_field: str = "display"
    external_url_field: str = ""
    embed_model: str = ""  # empty string means "use the global default at ingest/search time"
    version_boost: bool = False  # when True, newer product generations rank higher in search results
    intent_label: str = ""  # semantic category for intent detection (e.g. "device", "accessory", "smartwatch", "tablet")
    slug: str = ""  # URL-friendly identifier enabling /v1/indexes/{slug}/... resolution
    # Affinity dimensions discovered at rebuild time — drives generic personalisation scoring.
    # Each entry: {"field": str, "label": str, "boost": float, "enabled": bool, "values": list[str], "derived_from": str|None}
    affinity_dimensions: list[dict] = []
    # Controls how viewed/purchased items are scored per sub-policy.
    # viewed: item seen but not bought (active interest); purchased: need fulfilled.
    viewed_item_policy: dict = {
        "viewed":    {"mode": "penalise", "value": 0.05},
        "purchased": {"mode": "penalise", "value": 0.30},
    }
    # Operator-defined merchandising boost rules.
    # Each entry: {"id": str, "label": str, "enabled": bool, "boost": float,
    #              "criteria": [{"field": str, "operator": str, "value": str}, ...]}
    boost_rules: list[dict] = []
    # Operator-configured field-level search/facet properties.
    # Persisted here so they survive rebuilds (which recreate the Typesense collection).
    # Each entry: {"name": str, "facet": bool, "multi_value": bool, "searchable": bool}
    field_config: list[dict] = []
    # Per-index chat persona: how the chat assistant refers to items, whether it compares
    # them, and any additional operator-written instructions. Unset keys fall back to
    # defaults (see chat/service.py _CHAT_PERSONA_DEFAULTS) — {} behaves identically to
    # today's fixed prompt.
    chat_persona_config: dict = {}
    # Image search: {"enabled": bool, "field": str, "last_run": {...}}. ``field``
    # names the doc field holding the product image URL (a string or list of URLs).
    image_search: dict = {}
    # Product details page API: {"enabled": bool, "fields": [{"name", "label", "enabled"}]}.
    # Only enabled fields are returned (see services/domain/pdp_config.py).
    pdp_config: dict = {}
    # Document chunking (see services/domain/chunking.py, docs/chunkingDesign.md):
    # ChunkingConfig fields plus ``applied`` — whether the collection was built
    # with chunk fields. {} = not configured yet; defaults from the source type.
    chunking: dict = {}
    # Cache of resolved superlative-query concepts ("cheapest" -> price concept)
    # to this index's actual field names. Write-through cache — populated lazily
    # the first time a concept is resolved live, not recomputed on every request.
    # {} is always safe: chat/service.py falls back to live resolution when a
    # concept isn't (yet) in the cache. See docs/superlativePriceDesign.md.
    superlative_field_map: dict = {}

    @field_serializer("connectors")
    def _redact_connector_secrets(self, connectors: list[dict]) -> list[dict]:
        """Responses never include connector secrets (storage writes ``connectors`` directly)."""
        from isp.services.infra.connector_secrets import redact
        return [redact(c) if isinstance(c, dict) else c for c in connectors]


class IngestStatus(BaseModel):
    """Tracks the live state of an ingest or rebuild background job."""
    index_id: str
    state: str = "idle"      # idle | queued | running | done | error
    total: int = 0
    indexed: int = 0
    crawled: int = 0         # pages / products fetched so far (indexed lags by one batch)
    retries: int = 0         # source requests retried (rate limits, server errors)
    failed: int = 0          # documents that could not be written
    error: str = ""


class IntentLabelUpdate(BaseModel):
    """Request body for setting or clearing the intent label on an index."""
    intent_label: str


class MappingConfig(BaseModel):
    """
    Request body for saving field renames, value overrides, and static fields onto a connector.

    ``field_map`` and ``value_map`` are REST-specific; they are ignored for sitemap and gsheet
    connectors.  ``static_fields`` applies to every connector type — constant key-value pairs
    stamped onto every document at ingest time, overriding any same-named field from the source.

    Sending empty dicts clears any previously saved entries.
    """
    field_map:     dict[str, str]            = {}
    value_map:     dict[str, dict[str, str]] = {}
    static_fields: dict[str, str]            = {}
