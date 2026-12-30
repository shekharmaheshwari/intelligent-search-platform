// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/** Mode + magnitude for one item-interaction sub-policy. */
export interface ItemPolicy {
  mode:  'penalise' | 'neutral' | 'boost';
  value: number;
}

/**
 * Per-index policy controlling how viewed and purchased items are scored.
 * Stored in ``indexes.viewed_item_policy``.
 *
 * viewed:    item seen but not bought — active interest, need unfulfilled.
 * purchased: item bought (durable good) — need satisfied, reduce re-surfacing.
 */
export interface ViewedItemPolicy {
  viewed:    ItemPolicy;
  purchased: ItemPolicy;
}

/**
 * One discovered affinity dimension for an index.
 * Stored in ``indexes.affinity_dimensions`` and used by the personalisation engine.
 */
export interface AffinityDimension {
  field:        string;
  label:        string;
  boost:        number;
  enabled:      boolean;
  values:       string[];
  derived_from: string | null;
  /** Only set when derived_from === 'price' — auto-computed per-index cut points, operator-editable. */
  thresholds?:  { budget_max: number; mid_max: number } | null;
}

/** One criterion in a boost rule — field + operator + value. */
export interface BoostCriterion {
  field:    string;
  operator: 'equals' | 'contains' | 'regex';
  value:    string;
  /** Display title for id-field targets picked via Browse. Persisted so title survives page reload. Backend ignores it. */
  _title?:  string;
}

/**
 * One operator-defined merchandising boost rule.
 * trigger: ALL must match (AND) — activates the rule. Supports __search_term__ field.
 * targets: ANY one must match (OR) — selects which documents get the boost.
 * Rules without a __search_term__ trigger fire on browse; those with one fire on search.
 * Stored in ``indexes.boost_rules``.
 */
export interface BoostRule {
  id:       string;
  label:    string;
  enabled:  boolean;
  boost:    number;       // 0.00–1.00 (clamped server-side)
  trigger:  BoostCriterion[];
  targets:  BoostCriterion[];
}

/**
 * One Typesense-native synonym set for an index's collection.
 * ``root`` unset: every word in ``synonyms`` is mutually interchangeable.
 * ``root`` set: searching the root also matches the synonyms, but not vice versa.
 */
export interface Synonym {
  id:       string;
  synonyms: string[];
  root?:    string;
}

/**
 * Per-index chat persona config — how the chat assistant refers to items, whether it
 * compares them, and any additional operator-written instructions. Unset fields fall
 * back to defaults server-side (item_noun: "product", enable_comparison: true,
 * additional_instructions: ""), so GET always returns fully-populated values.
 * Stored in ``indexes.chat_persona_config``.
 */
export interface ChatPersonaConfig {
  item_noun:               string;
  enable_comparison:       boolean;
  additional_instructions: string;
}

/**
 * Full metadata for one ISP source, mirroring the backend ``IndexMeta`` Pydantic model.
 * ``is_external=true`` means ISP reads/writes a pre-existing Typesense collection;
 * ``collection_name`` is empty for external sources, ``isp_{id}`` for managed ones.
 */
export interface IndexMeta {
  id: string;
  name: string;
  description: string;
  created_at: string;
  collection_name: string;
  connectors: ConnectorConfig[];
  doc_count: number;
  is_external?: boolean;
  external_collection?: string;
  external_filter?: string;
  external_query_by?: string;
  external_title_field?: string;
  external_url_field?: string;
  /** Per-index embedding model override. Empty string means "use the global default". */
  embed_model?: string;
  /** When true, newer product generations receive a small relevance boost at search time. */
  version_boost?: boolean;
  /** Inferred intent category label (e.g. "product_search") used to pre-fill the suggestions category field. */
  intent_label?: string | null;
  /** URL-friendly identifier — usable anywhere {id_or_slug} is accepted in the public API. */
  slug?: string;
  /** Affinity dimensions discovered after the last rebuild. Drives per-index personalisation. */
  affinity_dimensions?: AffinityDimension[];
}

/** Connector configuration stored in the ``connectors`` JSONB column on an index. */
export interface ConnectorConfig {
  type: 'rest' | 'sitemap' | 'gsheet' | 'shopify' | 'json_file' | 's3' | 'external';
  url?: string;
  [key: string]: unknown;
}

/** Form values for a REST API connector, sent to POST /v1/indexes/{id}/ingest/rest or rebuild. */
/** How the REST connector authenticates. Mirrors backend ``RestAuthConfig``. */
export interface RestAuthConfig {
  type: 'none' | 'api_key' | 'oauth2';
  key_name?: string;
  key_value?: string;
  key_in?: 'header' | 'query';
  token_url?: string;
  grant_type?: 'client_credentials' | 'password' | 'refresh_token';
  client_id?: string;
  client_secret?: string;
  username?: string;
  password?: string;
  refresh_token?: string;
  scope?: string;
  audience?: string;
  client_auth?: 'body' | 'basic';
  body_format?: 'form' | 'json';
  extra_params?: Record<string, string>;
  token_headers?: Record<string, string>;
  token_field?: string;
  token_prefix?: string;
  header_name?: string;
}

export interface RestConnectorConfig {
  url: string;
  method: string;
  headers: Record<string, string>;
  auth?: RestAuthConfig;
  body?: string;
  result_path?: string;
  id_field?: string;
  title_field?: string;
  content_field?: string;
  url_field?: string;
  pre_processor?: string;
}

/** Form values for a Google Sheets connector. */
/** Shopify store connector (POST /v1/indexes/{id}/ingest/shopify or rebuild). */
export interface ShopifyConnectorConfig {
  type: 'shopify';
  /** mystore.myshopify.com or the storefront URL. */
  store_url: string;
  /**
   * Admin API access token (read_products); empty reads the public /products.json.
   * Write-only: responses always have "" here and say whether one is saved in
   * ``access_token_saved``. Send null to keep the saved token, "" to remove it.
   */
  access_token: string | null;
  /** Set by the API: a token is stored (encrypted) for this connector. */
  access_token_saved?: boolean;
  /** Admin API version, YYYY-MM. */
  api_version: string;
  /** 0 = every product. */
  max_products: number;
  include_unavailable: boolean;
  /** Admin API only: also read draft and archived products. */
  include_drafts: boolean;
}

export interface GSheetConnectorConfig {
  type: 'gsheet';
  spreadsheet_id: string;
  sheet_name: string;
  id_column: string;
  title_column: string;
  content_column: string;
  url_column: string;
  /** Maps column headers to top-level ISP document field names for additional fields beyond the four core fields. */
  field_map: Record<string, string>;
  /** When true, rows where every column is empty are silently skipped. */
  skip_empty_rows: boolean;
  /** 1-based row number that contains column headers. */
  header_row: number;
}

/**
 * Form values for an AWS S3 connector.
 * The credential fields are optional and per-run: the backend uses them for the one
 * ingest/rebuild they are sent with and never stores them. Omitted = the backend's
 * own IAM role / environment credentials.
 */
export interface S3ConnectorConfig {
  type: 's3';
  bucket: string;
  /** Only objects whose key starts with this prefix are read. Empty = whole bucket. */
  prefix: string;
  /** Bucket region. Empty = the backend's AWS_REGION. */
  region: string;
  /** Custom endpoint for S3-compatible stores (MinIO, LocalStack). Empty = AWS. */
  endpoint_url: string;
  /** Object key must contain at least one of these substrings. Empty array = no filter. */
  include_patterns: string[];
  /** Object key must not contain any of these substrings. Empty array = no filter. */
  exclude_patterns: string[];
  /** Ceiling on the number of objects read in one ingest. Ignored when read_all is true. */
  max_objects: number;
  /** Read every matching object under the prefix, ignoring max_objects. */
  read_all: boolean;
  /** Objects larger than this many megabytes are skipped. */
  max_object_mb: number;
  /** For JSON objects that are a dict: the key holding the record array. Empty = auto-detect. */
  root_key: string;
  id_field: string;
  title_field: string;
  content_field: string;
  url_field: string;
  access_key_id?: string;
  secret_access_key?: string;
  /** Only for temporary (STS / SSO) credentials. */
  session_token?: string;
}

/** Form values for a sitemap crawler connector. */
export interface SitemapConnectorConfig {
  url: string;
  /** How pages are found: sitemap at url (default), follow links under url, or just the page at url. */
  discovery?: 'sitemap' | 'links' | 'single';
  /** 'links' only: how many links away from url to follow (default 5, max 20). */
  max_depth?: number;
  max_pages: number;
  content_selector: string;
  /** URL must contain at least one of these substrings. Empty array = no filter. */
  include_patterns: string[];
  /** URL must not contain any of these substrings. Empty array = no filter. */
  exclude_patterns: string[];
  /** Maps HTML meta tag names (e.g. "article-author") to top-level ISP document field names (e.g. "author"). Promoted fields become filterable in Typesense. */
  meta_fields: Record<string, string>;
  /** Override the default 'ISP-Crawler/1.0' User-Agent. Use a browser UA for sites that block automated crawlers. */
  user_agent: string;
  /** Crawl workers scale with sitemap size: one worker per this many pages (server default 1000). */
  pages_per_worker?: number;
  /** Ceiling on parallel crawl workers (server default 8, max 32). */
  max_workers?: number;
}

/**
 * Live state of an ingest or rebuild background job, polled every ~1.2 s.
 * ``state`` progresses: idle → queued → running → done | error.
 */
export interface IngestStatus {
  index_id: string;
  state: 'idle' | 'queued' | 'running' | 'done' | 'error';
  total: number;
  indexed: number;
  /** Website and Shopify: pages / products fetched so far (indexed lags a batch behind). */
  crawled?: number;
  /** Source requests retried (rate limits, server errors). */
  retries?: number;
  /** Documents that could not be written. */
  failed?: number;
  error: string;
}

/** Paginated response from the search and list-documents endpoints. */
export interface SearchResult {
  hits: Array<{ document: DocumentItem }>;
  found: number;
  page: number;
}

/** Canonical search result document shape returned by the backend. */
export interface DocumentItem {
  id: string;
  title: string;
  content: string;
  url: string;
  source_type: string;
  indexed_at: number;
  metadata?: string;
  [key: string]: unknown;
}

/** Which documents the Documents tab lists: everything, hand-entered only, or connector-ingested only. */
export type DocumentOrigin = 'all' | 'manual' | 'connector';

/** One input in the manual document form, derived from the index's collection schema. */
export interface ManualFormField {
  name:     string;
  /** Typesense type, e.g. ``string``, ``string[]``, ``int32``, ``float``, ``bool``. */
  type:     string;
  required: boolean;
  /** ``core`` = title/content/url, ``editorial`` = ranking signals, ``field`` = index-specific. */
  group:    'core' | 'editorial' | 'field';
}

/** Values entered for a manual document, keyed by field name. */
export type ManualDocFields = Record<string, string | number | boolean | string[] | number[]>;

/** Stats of the most recent product-image indexing run for an index. */
export interface ImageIndexRun {
  state: 'running' | 'done' | 'error';
  model?: string;
  started_at?: number;
  finished_at?: number;
  docs?: number;
  with_image?: number;
  cached?: number;
  embedded?: number;
  failed?: number;
  indexed?: number;
  error?: string;
}

/** Image search config and status for one index (``GET /indexes/{id}/image-search``). */
export interface ImageSearchState {
  enabled:         boolean;
  /** Doc field holding the product image URL (string, list of URLs, or objects with url/src). */
  field:           string;
  /** Global image embedding model id; ``""`` when none is selected in Settings. */
  model:           string;
  model_available: boolean;
  last_run:        ImageIndexRun | null;
  /** Another pass is queued: the config changed (or re-index was asked) during the current run. */
  queued?:         boolean;
  /** True when images were indexed with a different model than the current one. */
  stale:           boolean;
  /** Fields that look like they hold image URLs, best first. */
  candidates:      { field: string; coverage: number }[];
}

/** One image search hit: the document plus its cosine distance (0 = identical). */
export interface ImageSearchHit { document: DocumentItem; vector_distance: number }

export interface ImageSearchResult {
  found: number;
  page:  number;
  hits:  ImageSearchHit[];
  model: string;
}

/** Operator-configured properties for a single Typesense field. */
export interface FieldConfig {
  facet:       boolean;
  multi_value: boolean;
  searchable:  boolean;
  chat:        boolean;
  /**
   * Which superlative/filter concept (e.g. "price", "customer_eligibility")
   * this field represents on this index, or "" if none — an explicit
   * operator declaration read/written via the Fields tab's Concept control,
   * persisted to indexes.superlative_field_map on the backend.
   */
  concept?:    string;
}

/** One field entry returned by GET /indexes/{id}/fields. */
export interface FieldEntry extends FieldConfig {
  name:     string;
  type:     string;
  optional: boolean;
  /** True for internal ISP fields (id, vec, indexed_at) — not editable. */
  system:   boolean;
}

/**
 * Connector mapping config sent to ``PUT /v1/indexes/{id}/connectors/mapping``.
 * ``field_map`` renames source keys before indexing; ``value_map`` rewrites field
 * values after renaming; ``static_fields`` injects constant key→value pairs into
 * every document regardless of source data.  All maps are applied at ingest time,
 * not at query time.
 */
export interface MappingConfig {
  field_map:     Record<string, string>;
  value_map:     Record<string, Record<string, string>>;
  /** Constant key→value pairs stamped onto every document at ingest time. */
  static_fields: Record<string, string>;
}
