# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Thin wrapper around the Typesense Python SDK.

All Typesense I/O goes through this module.  The client is a lazy singleton
so only one HTTP connection pool is created per process.

ISP-managed collections are named ``isp_{index_id}``.
External collections (e.g. ``catalog``) are pre-existing and written to
via the write-back path during rebuild.
"""
from __future__ import annotations
import json
import typesense
from isp.config import settings
from isp.services.domain import chunking, search_relevance

# Image search fields, added by ensure_img_vec_field. System fields: never
# editable in the field editor, never shown in forms or used as facets/boosts.
#   img_vec — image embedding of the product image
#   img_ok  — true while img_vec matches the configured image field. Typesense
#             keeps a vector searchable after it is nulled or the doc is
#             upserted without it, so image search filters on img_ok:true.
IMG_VEC_FIELD = "img_vec"
IMG_OK_FIELD = "img_ok"
IMAGE_SYSTEM_FIELDS = frozenset({IMG_VEC_FIELD, IMG_OK_FIELD})

# Vector dimension for newly created ISP collections.
# Updated at runtime by settings_service.set_embed_model() when the operator
# changes the embedding model.  Existing collections retain the dimension they
# were created with; only new collections (or collections recreated after a
# full rebuild) pick up the new value.
_VEC_DIM = 1024
_client: typesense.Client | None = None


def set_vec_dim(dim: int) -> None:
    """
    Update the vector dimension used when provisioning new ISP collections.

    Called by ``settings_service.set_embed_model()`` whenever the operator
    switches to a model with a different output dimension.  The change is
    immediately effective for any ``create_collection`` calls made afterward.
    """
    global _VEC_DIM
    _VEC_DIM = dim


def get_vec_dim() -> int:
    """Return the currently configured vector dimension for new ISP collections."""
    return _VEC_DIM


def get_client() -> typesense.Client:
    """Return (and lazily create) the shared Typesense client."""
    global _client
    if _client is None:
        _client = typesense.Client({
            "nodes": [{"host": settings.typesense_host, "port": settings.typesense_port, "protocol": "http"}],
            "api_key": settings.typesense_api_key,
            "connection_timeout_seconds": 10,
        })
    return _client


_embed_client: typesense.Client | None = None

# Built-in models run on Typesense's CPU: loading one, or embedding a batch of long
# pages during a big crawl, can take far longer than the shared client's 10 s.
EMBED_TIMEOUT_SECONDS = 300


def get_embed_client() -> typesense.Client:
    """Return (and lazily create) the long-timeout client used for built-in embedding."""
    global _embed_client
    if _embed_client is None:
        _embed_client = typesense.Client({
            "nodes": [{"host": settings.typesense_host, "port": settings.typesense_port, "protocol": "http"}],
            "api_key": settings.typesense_api_key,
            "connection_timeout_seconds": EMBED_TIMEOUT_SECONDS,
        })
    return _embed_client


def collection_name(index_id: str) -> str:
    """Derive the Typesense collection name for an ISP-managed index."""
    return f"isp_{index_id}"


def create_collection(index_id: str, vec_dim: int | None = None) -> None:
    """
    Provision a new ISP-managed Typesense collection.

    Idempotent — does nothing if the collection already exists.
    The ``vec`` field is optional so documents without embeddings can still
    be stored (e.g. when VOYAGE_API_KEY is not set).

    ``vec_dim`` allows the caller to specify the vector dimension for a
    per-index embedding model; falls back to the global ``_VEC_DIM`` when omitted.
    """
    dim = vec_dim if vec_dim is not None else _VEC_DIM
    name = collection_name(index_id)
    client = get_client()
    try:
        client.collections[name].retrieve()
        return  # already exists
    except Exception:
        pass
    client.collections.create({
        "name": name,
        "fields": [
            {"name": "title",       "type": "string"},
            {"name": "content",     "type": "string"},
            {"name": "url",         "type": "string", "optional": True},
            {"name": "source_type", "type": "string", "facet": True},
            {"name": "indexed_at",  "type": "int64"},
            # metadata stores a JSON string so rich catalog data (images, price,
            # manufacturer, etc.) survives into ISP-managed collections intact.
            {"name": "metadata",    "type": "string", "optional": True, "index": False},
            # Editorial signals — top-level so Typesense can sort and filter on them.
            {"name": "popularity",            "type": "int32",    "optional": True, "sort": True},
            {"name": "is_featured",           "type": "bool",     "optional": True},
            {"name": "version_score",         "type": "float",    "optional": True},
            {"name": "boost_queries_equal",   "type": "string[]", "optional": True},
            {"name": "boost_queries_contains","type": "string[]", "optional": True},
            {"name": "vec",                   "type": "float[]",  "num_dim": dim, "optional": True},
            # Chunk fields (parent_id, chunk_index, …) — see services/domain/chunking.py.
            *chunking.SCHEMA_FIELDS,
            # Wildcard — accepts any extra top-level string field promoted via
            # SitemapConnectorConfig.meta_fields without requiring schema changes.
            {"name": ".*", "type": "auto"},
        ],
    })


def drop_collection(index_id: str) -> None:
    """
    Delete an ISP-managed index's collection. Silently ignores missing collections.

    ``isp_{id}`` is either a physical collection or (after a rebuild through
    ``collection_swap``) an alias for ``isp_{id}__v{n}``. Both are removed, with
    every versioned collection of the index, so the next ``create_collection``
    starts clean.
    """
    client = get_client()
    name = collection_name(index_id)
    try:
        versions = versioned_collections(index_id)
    except Exception:
        versions = []
    for coll in [name, *versions]:
        try:
            client.collections[coll].delete()
        except Exception:
            pass
    try:
        client.aliases[name].delete()
    except Exception:
        pass


# ── Versioned collections behind an alias (see services/infra/collection_swap.py) ──
# A rebuild writes into ``isp_{id}__v{n}`` and then points the alias ``isp_{id}``
# at it. Typesense resolves aliases for documents, search and schema calls, so
# everything addressed by ``collection_name(index_id)`` keeps working. Typesense
# refuses an alias named like an existing collection, so the physical
# ``isp_{id}`` of an older index is deleted right before its first alias is set.

VERSION_SEP = "__v"


def _not_found(exc: Exception) -> bool:
    import typesense.exceptions
    return isinstance(exc, typesense.exceptions.ObjectNotFound)


def alias_target(index_id: str) -> str | None:
    """
    Physical collection the alias ``isp_{id}`` points to, or None when there is no alias.

    Raises on any other failure (connection, auth): callers decide what to
    delete from this answer, so "couldn't ask" must never look like "no alias".
    """
    try:
        return get_client().aliases[collection_name(index_id)].retrieve().get("collection_name")
    except Exception as exc:
        if _not_found(exc):
            return None
        raise


def point_alias(index_id: str, physical: str) -> None:
    """Point the alias ``isp_{id}`` at ``physical`` (creates or swaps it in one call)."""
    get_client().aliases.upsert(collection_name(index_id), {"collection_name": physical})


def has_physical(name: str) -> bool:
    """True when a real collection (not just an alias) is named ``name``. Raises unless it's a 404."""
    try:
        return get_client().collections[name].retrieve().get("name") == name
    except Exception as exc:
        if _not_found(exc):
            return False
        raise


def delete_physical(name: str) -> None:
    """Delete one physical collection by its exact name (missing is fine)."""
    try:
        get_client().collections[name].delete()
    except Exception:
        pass


def versioned_collections(index_id: str) -> list[str]:
    """Every ``isp_{id}__v*`` collection, oldest first. Raises when the list can't be read."""
    prefix = collection_name(index_id) + VERSION_SEP
    names = [c["name"] for c in get_client().collections.retrieve() if str(c.get("name", "")).startswith(prefix)]
    return sorted(names, key=lambda n: int(n[len(prefix):]) if n[len(prefix):].isdigit() else 0)


def copy_collection(source: str, target: str) -> int:
    """
    Create physical ``target`` with ``source``'s schema and synonym sets, and copy
    every document (vectors included). Returns how many documents were copied.

    Raises:
        RuntimeError: Any document was rejected (the copy is incomplete).
    """
    client = get_client()
    src = client.collections[source].retrieve()
    schema = {"name": target, "fields": [{k: v for k, v in f.items()} for f in src.get("fields", [])]}
    if src.get("synonym_sets"):
        schema["synonym_sets"] = src["synonym_sets"]
    client.collections.create(schema)
    raw = client.collections[source].documents.export()
    docs = [json.loads(line) for line in raw.splitlines() if line.strip()]
    copied = 0
    for i in range(0, len(docs), 500):
        results = client.collections[target].documents.import_(docs[i:i + 500], {"action": "upsert"})
        copied += sum(1 for r in results if r.get("success"))
    if copied != len(docs):
        raise RuntimeError(f"Only {copied} of {len(docs)} documents copied from {source} to {target}")
    return copied


def live_isp_collections() -> list[str]:
    """
    Names that serve ISP indexes right now: each alias ``isp_{id}`` and each
    physical ``isp_{id}`` without one. Versioned collections (live, being built
    or kept for rollback) are left out, so callers never see an index twice.
    """
    try:
        aliases = [a["name"] for a in get_client().aliases.retrieve().get("aliases", [])
                   if str(a.get("name", "")).startswith("isp_")]
    except Exception:
        aliases = []
    physical = [c["name"] for c in list_all_collections()
                if str(c.get("name", "")).startswith("isp_") and VERSION_SEP not in c["name"]]
    return sorted(set(aliases) | set(physical))


def collection_vec_dim(index_id: str) -> int | None:
    """
    Dimension of the collection's ``vec`` field, or None if the collection or field
    is missing. Connection and server errors propagate: "couldn't read the schema"
    must not look like "nothing to change".
    """
    import typesense.exceptions
    try:
        fields = get_client().collections[collection_name(index_id)].retrieve().get("fields", [])
    except typesense.exceptions.ObjectNotFound:
        return None
    for f in fields:
        if f.get("name") == "vec":
            return int(f.get("num_dim") or 0) or None
    return None


# Vector field settings carried over when only the dimension changes.
_VEC_KEEP = ("type", "optional", "index", "store", "vec_dist", "hnsw_params")


def set_collection_vec_dim(index_id: str, dim: int) -> None:
    """
    Change the ``vec`` field's dimension in place (drop and re-add it in one
    schema update), keeping its other settings and the rest of the collection —
    facets, synonym sets, curation — untouched. Existing vectors are lost, so
    callers only do this on an empty collection.
    """
    col = get_client().collections[collection_name(index_id)]
    fields = {f["name"]: f for f in col.retrieve().get("fields", [])}
    old = fields.get("vec") or {}
    new = {"name": "vec", "type": "float[]", "optional": True,
           **{k: old[k] for k in _VEC_KEEP if k in old}, "num_dim": dim}
    col.update({"fields": [{"name": "vec", "drop": True}, new]})


def record_count(index_id: str) -> int:
    """Raw number of records (chunks included) in an ISP-managed collection."""
    return int(get_client().collections[collection_name(index_id)].retrieve().get("num_documents", 0))


def migrate_isp_fields() -> None:
    """
    Idempotent schema migration: add new fields to every existing ``isp_*``
    collection that does not yet have them.

    Called once at startup so collections created before a schema change are
    updated without requiring a full rebuild.  Errors are swallowed — a missing
    field means the feature is simply inactive for that collection until rebuilt.
    """
    import logging
    log = logging.getLogger(__name__)
    _new_fields = [
        {"name": "version_score",          "type": "float",    "optional": True},
        {"name": "boost_queries_equal",    "type": "string[]", "optional": True},
        {"name": "boost_queries_contains", "type": "string[]", "optional": True},
        *chunking.SCHEMA_FIELDS,
    ]
    try:
        client = get_client()
        collections = client.collections.retrieve()
        log.info("migrate_isp_fields: checking %d collections", len(collections))
        for col in collections:
            name = col["name"]
            # Migrate ISP-managed collections and the shared catalog collection.
            if not name.startswith("isp_") and name != "catalog":
                continue
            existing = {f["name"] for f in col.get("fields", [])}
            to_add = [f for f in _new_fields if f["name"] not in existing]
            if to_add:
                client.collections[name].update({"fields": to_add})
                log.info("migrate_isp_fields: added %s to collection=%s",
                          [f["name"] for f in to_add], name)
    except Exception:
        # Swallowed intentionally — a missing field means the feature is simply
        # inactive for that collection until rebuilt. Logged so a startup-time
        # failure (e.g. Typesense unreachable) is still visible somewhere,
        # since it otherwise leaves every isp_* collection silently un-migrated.
        log.error("migrate_isp_fields: migration failed, one or more collections "
                   "may be left un-migrated", exc_info=True)


def import_documents(index_id: str, docs: list[dict]) -> list[str | None]:
    """Upsert documents; returns one entry per doc: None on success, else Typesense's error."""
    if not docs:
        return []
    import logging
    log = logging.getLogger(__name__)
    results = get_client().collections[collection_name(index_id)].documents.import_(
        docs, {"action": "upsert"},
    )
    errors: list[str | None] = []
    for r in results:
        if r.get("success"):
            errors.append(None)
        else:
            log.error("Typesense upsert failure: %s", r)
            errors.append(str(r.get("error") or "upsert failed"))
    errors += ["no response from Typesense"] * (len(docs) - len(errors))
    if all(errors):
        log.error("All %d upserts failed. First doc sample: %s",
                  len(docs), {k: v for k, v in list(docs[0].items())[:6] if k != "vec"})
    return errors


def upsert_documents(index_id: str, docs: list[dict]) -> int:
    """Upsert documents into an ISP-managed collection. Returns number of successful upserts."""
    return sum(1 for e in import_documents(index_id, docs) if e is None)


def count_documents(index_id: str) -> int:
    """Return the number of source documents in an ISP-managed collection (0 on error).

    Chunks of one document count once (``chunking.HEAD_FILTER``); falls back to
    the raw record count on collections without the chunk fields.
    """
    col = get_client().collections[collection_name(index_id)]
    try:
        return col.documents.search({"q": "*", "query_by": "title", "per_page": 0,
                                     "filter_by": chunking.HEAD_FILTER}).get("found", 0)
    except Exception:
        pass
    try:
        return col.retrieve().get("num_documents", 0)
    except Exception:
        return 0


# ── Built-in embedding models ────────────────────────────────────────────────
# Typesense ships ONNX embedding models (``ts/<name>``) that it runs in-process,
# so they need no API key or external server.  ISP uses them as one more
# embedding provider rather than as auto-embedding fields on isp_* collections:
# every consumer of raw vectors (hybrid search, customer-context blending, chat
# category vectors, the Redis cache) keeps working unchanged.
#
# Each model gets one scratch collection whose only job is to run it.  Texts are
# upserted under fixed ids ``0..n-1`` with ``return_doc=true`` so the import
# response carries the generated vector; the next call overwrites the same ids,
# so the collection never grows past one batch.  The ``_isp_embedder_`` prefix
# keeps it out of both ``isp_*`` scans and external-collection discovery.
EMBEDDER_COLLECTION_PREFIX = "_isp_embedder_"
_embedder_ready: set[str] = set()


def _embedder_collection_name(model_name: str) -> str:
    """``ts/all-MiniLM-L12-v2`` → ``_isp_embedder_ts_all_minilm_l12_v2``."""
    slug = "".join(c if c.isalnum() else "_" for c in model_name.lower())
    return EMBEDDER_COLLECTION_PREFIX + slug


def ensure_embedder_collection(model_name: str) -> str:
    """
    Create the scratch collection for ``model_name`` if needed; return its name.

    Creating it is what makes Typesense download (first time only, cached in its
    data dir) and load the model, which can take well over the shared client's
    10 s timeout on a slow link — so this one call uses a long-timeout client.
    """
    import typesense.exceptions
    name = _embedder_collection_name(model_name)
    if name in _embedder_ready:
        return name
    try:
        get_embed_client().collections.create({
            "name": name,
            "fields": [
                {"name": "text", "type": "string"},
                {"name": "vec", "type": "float[]",
                 "embed": {"from": ["text"], "model_config": {"model_name": model_name}}},
            ],
        })
    except typesense.exceptions.ObjectAlreadyExists:
        pass
    _embedder_ready.add(name)
    return name


def embed_with_builtin_model(model_name: str, texts: list[str]) -> list[list[float]]:
    """
    Embed ``texts`` with a Typesense built-in model (e.g. ``ts/all-MiniLM-L12-v2``).

    Returns one L2-normalised vector per text, or ``[]`` for a text Typesense
    could not embed (callers already treat empty vectors as "no embedding").
    Normalising keeps cosine scores identical while matching the unit-length
    vectors the other providers return.  Raises if Typesense is unreachable.
    """
    import logging
    log = logging.getLogger(__name__)
    if not texts:
        return []
    name = ensure_embedder_collection(model_name)
    docs = [{"id": str(i), "text": t} for i, t in enumerate(texts)]
    results = get_embed_client().collections[name].documents.import_(
        docs, {"action": "upsert", "return_doc": "true"},
    )
    vecs: list[list[float]] = []
    for r in results:
        raw = (r.get("document") or {}).get("vec") if r.get("success") else None
        if not raw:
            log.error("Typesense built-in embed failure (%s): %s", model_name, r.get("error"))
            vecs.append([])
            continue
        norm = sum(x * x for x in raw) ** 0.5 or 1.0
        vecs.append([x / norm for x in raw])
    return vecs


# ── Editorial ranking signals ────────────────────────────────────────────────
# All four post-retrieval ranking levers live in apply_editorial_boosts() so the
# lexical, hybrid (search_with_vec) and cross-catalog (catalog._rrf_search) paths
# stay in lock-step. See docs/scoreBoost.md and docs/trainedRescorerDesign.md.
_POP_CAP            = 1_000_000   # popularity is clamped here before any scaling
_POP_BROWSE_DIVISOR = 2_000_000   # empty-query browse: additive, up to +0.5
_POP_QUERY_COEFF   = 0.25         # non-empty query: relevance *= (1 + coeff * pop_norm)


BROWSE_SORT = "_eval(is_featured:true):desc,popularity:desc,_text_match:desc"


def _is_browse(q: str) -> bool:
    """A blank query or the Typesense ``*`` wildcard means "browse", not search."""
    qs = (q or "").strip()
    return not qs or qs == "*"


def apply_editorial_boosts(scores: dict, all_docs: dict, q: str, *, is_browse: bool) -> None:
    """
    Apply the four editorial ranking signals in place on ``scores``.

    Popularity's role depends on query intent:

    * **Empty-query browse** (``is_browse``): popularity is an additive bonus of
      up to +0.5 (``popularity / 2_000_000``) — the dominant ordering signal,
      since there is no query relevance to respect.
    * **Non-empty query**: popularity is a *bounded multiplicative* adjustment
      only — ``relevance *= (1 + _POP_QUERY_COEFF * pop_norm)`` where ``pop_norm``
      is the doc's popularity relative to the most-popular candidate in the
      result set. With the default coefficient (see ``_POP_QUERY_COEFF``) a
      perfectly popular doc gets a small capped lift, so it can reorder near-ties
      but never overtake a clearly more relevant result. An additive term on the
      RRF scale (max ≈ 0.016) cannot give that guarantee — see
      docs/trainedRescorerDesign.md.

    ``is_featured`` and ``boost_queries_equal``/``boost_queries_contains`` are
    explicit merchandising levers: they stay additive and may outrank pure
    relevance by design. Pinned hits are handled separately by the caller and
    always win.
    """
    q_lower = (q or "").lower().strip()

    pops = {did: min(int(doc.get("popularity") or 0), _POP_CAP)
            for did, doc in all_docs.items()}
    max_pop = max(pops.values(), default=0)

    for did, doc in all_docs.items():
        base = scores.get(did, 0.0)
        pop  = pops[did]

        # popularity — a learned signal; must not override query relevance
        if pop > 0:
            if is_browse:
                base += pop / _POP_BROWSE_DIVISOR
            elif max_pop > 0:
                base *= 1.0 + _POP_QUERY_COEFF * (pop / max_pop)

        # merchandising overrides — additive, intentionally allowed to win
        if doc.get("is_featured"):
            base += 0.5
        boost_eq = doc.get("boost_queries_equal") or []
        if q_lower and isinstance(boost_eq, list) and q_lower in [t.lower() for t in boost_eq if t]:
            base += 0.5
        boost_ct = doc.get("boost_queries_contains") or []
        if q_lower and isinstance(boost_ct, list) and any(t.lower() in q_lower for t in boost_ct if t):
            base += 0.3

        scores[did] = base


def _rerank_flat(raw: dict, q: str, is_browse: bool, hook=None, *,
                 editorial: bool = True, pinned_hits: list[str] | None = None) -> dict:
    """
    Re-rank a flat Typesense hit list by editorial boosts (+ an optional
    affinity hook), so the lexical path applies the same signals as RRF.

    Builds rank-based scores (1 / (K + rank + 1), K=60 — same constant as RRF)
    so boost magnitudes are in the right relative range. The original hit
    objects are preserved; only their order changes.

    ``editorial=False`` skips apply_editorial_boosts — used on the browse path,
    where Typesense has already sorted the whole collection by
    ``is_featured,popularity`` natively, so only the affinity hook needs to run.

    ``pinned_hits`` (in order) are forced back to the top after editorial boosts
    and the affinity hook are applied — mirrors ``search_with_vec`` so an
    editorial signal or affinity boost can never displace an operator-pinned
    result. Only pins
    already present in this page's hits are re-asserted; the caller's own
    ``pinned_hits`` Typesense param is what puts them there. (``search_with_vec``
    additionally fetches a pinned doc missing from the candidate set; the flat
    path relies on Typesense positioning instead.)
    """
    hits = raw.get("hits", [])
    if not hits:
        return raw
    K = 60
    scores: dict[str, float] = {}
    all_docs: dict[str, dict] = {}
    for rank, hit in enumerate(hits):
        doc = hit.get("document", {})
        did = doc.get("id", str(rank))
        scores[did] = 1.0 / (K + rank + 1)
        all_docs[did] = doc
    if editorial:
        apply_editorial_boosts(scores, all_docs, q, is_browse=is_browse)
    if hook is not None:
        hook(scores, all_docs)
    if pinned_hits:
        pin_base = max(scores.values(), default=0.0) + 10.0
        n = len(pinned_hits)
        for pos, pid in enumerate(pinned_hits):
            if pid in scores:
                scores[pid] = pin_base + (n - pos)
    hit_by_id = {hit["document"]["id"]: hit for hit in hits if "document" in hit}
    ranked = sorted(all_docs.keys(), key=lambda d: scores[d], reverse=True)
    # Stamp text_match from the adjusted score so PLP clients that sort by
    # hit.text_match preserve the backend's ranking rather than reverting to the
    # original Typesense text-match order.
    return {**raw, "hits": [
        {**hit_by_id[d], "text_match": int(scores[d] * 100_000)}
        for d in ranked if d in hit_by_id
    ]}


def _qb_and_weights(qb: str) -> tuple[str, str]:
    """Build the query_by_weights string matching a comma-separated query_by field list."""
    fields = qb.split(",")
    weights = ",".join("3" if f == "aliases" else "2" if f == "title" else "1" for f in fields)
    return qb, weights


def _drop_field(qb: str, field: str) -> str:
    return ",".join(f for f in qb.split(",") if f != field)


def _exclude_params(exclude_vec: bool) -> dict:
    """
    ``exclude_fields`` for result payloads. The image vector (``img_vec``) is
    only used for image-search ranking, so it is never returned; ``vec`` is
    dropped too when ``exclude_vec`` is set.
    """
    return {"exclude_fields": "vec,img_vec" if exclude_vec else "img_vec"}


# Grouped vector leg: k nearest chunks to fetch per wanted document (capped).
_GROUPED_K_FACTOR = 8
_GROUPED_K_MAX = 2000


def _group_params(group_chunks: bool) -> dict:
    """One hit per source document: group chunk records by ``parent_id``."""
    return {"group_by": chunking.GROUP_FIELD, "group_limit": 1} if group_chunks else {}


def flatten_groups(raw: dict) -> dict:
    """Turn a grouped response back into the flat ``hits`` shape: each group's
    hits (``group_limit`` of them, best first), groups in rank order."""
    if "grouped_hits" not in raw:
        return raw
    hits = [h for g in raw["grouped_hits"] for h in g.get("hits", [])]
    return {**{k: v for k, v in raw.items() if k != "grouped_hits"}, "hits": hits}


def search_documents(index_id: str, q: str, mode: str, page: int, per_page: int,
                     exclude_vec: bool = False, post_rrf_hook=None,
                     filter_by: str | None = None,
                     pinned_hits: list[str] | None = None,
                     query_by: str | None = None,
                     facet_fields: list[str] | None = None,
                     group_chunks: bool = False) -> dict:
    """
    Single-pass lexical search on an ISP-managed collection.

    Hybrid mode falls back to lexical here; the caller (``search_with_vec``) handles
    the actual RRF merge when a query vector is available.

    ``exclude_vec`` tells Typesense not to return the ``vec`` field at all so the
    large embedding array is never transferred — useful for public-facing endpoints.

    ``post_rrf_hook`` is an optional callable(scores, all_docs) applied after
    retrieval to reorder results by customer affinity — the same hook used by
    ``search_with_vec``.  This enables personalisation on empty-query browse where
    no query vector is available for blending.

    ``group_chunks`` returns one hit per source document (its best chunk) on
    chunked indexes; ``found`` then counts documents, not chunks.
    """
    name = collection_name(index_id)
    client = get_client()
    extra: dict = {**_exclude_params(exclude_vec), **_group_params(group_chunks)}

    _pin_param: dict = (
        {"pinned_hits": ",".join(f"{d}:{i + 1}" for i, d in enumerate(pinned_hits))}
        if pinned_hits else {}
    )

    if mode == "semantic":
        fb_params: dict = {"filter_by": filter_by} if filter_by else {}
        raw = client.collections[name].documents.search({
            "q": "*", "query_by": "title",
            "vector_query": f"vec:([],  k:{per_page})",
            "page": page, "per_page": per_page, **extra, **fb_params, **_pin_param,
        })
        return _rerank_flat(flatten_groups(raw), q, _is_browse(q), post_rrf_hook, pinned_hits=pinned_hits)

    fb_params: dict = {"filter_by": filter_by} if filter_by else {}
    facet_params: dict = {"facet_by": ",".join(facet_fields), "max_facet_values": 100} if facet_fields else {}
    _qb, _qb_weights = _qb_and_weights(query_by or "title,content,aliases")
    base_params: dict = {
        "q": q, "query_by": _qb,
        "query_by_weights": _qb_weights,
        "num_typos": 2,
        "page": page, "per_page": per_page, **extra, **fb_params, **_pin_param, **facet_params,
    }

    browse = _is_browse(q)

    def _search_with_sort(sort_by: str, *, editorial: bool) -> dict:
        params = base_params
        try:
            raw = client.collections[name].documents.search({**params, "sort_by": sort_by})
        except Exception as e:
            # Collections created before `aliases` existed in the schema
            # (not yet rebuilt since it was added) 404 on any query_by that
            # references it — retry without it, keeping the requested sort so
            # browse still orders by is_featured/popularity.
            if "aliases" in params["query_by"].split(",") and "aliases" in str(e):
                qb, weights = _qb_and_weights(_drop_field(params["query_by"], "aliases"))
                params = {**params, "query_by": qb, "query_by_weights": weights}
                try:
                    raw = client.collections[name].documents.search({**params, "sort_by": sort_by})
                except Exception:
                    raw = client.collections[name].documents.search({**params, "sort_by": "_text_match:desc"})
            else:
                raw = client.collections[name].documents.search({**params, "sort_by": "_text_match:desc"})
        result = _rerank_flat(flatten_groups(raw), q, browse, post_rrf_hook, editorial=editorial, pinned_hits=pinned_hits)
        # Promote facet_counts to a normalized dict if Typesense returned them
        if facet_fields and "facet_counts" in result:
            result = {**result, "facet_counts": _parse_facet_counts(result["facet_counts"])}
        return result

    if browse:
        # Empty-query browse: let Typesense order the whole collection by the
        # editorial signals so pagination is correct across every page. The
        # Python pass only runs the affinity hook (editorial=False) — popularity
        # is already baked into the sort, re-adding it would double-count.
        # _eval(...) rather than is_featured:desc: Typesense sorts a missing
        # value below an explicit false, so an un-featured doc would stay on top.
        return _search_with_sort(BROWSE_SORT, editorial=False)

    # Non-empty query: retrieve by pure text relevance, then _rerank_flat applies
    # the query-aware editorial rule (bounded multiplicative popularity, additive
    # merchandising) identically to the RRF path.
    return _search_with_sort("_text_match:desc", editorial=True)


def search_with_vec(
    index_id: str,
    q: str,
    vec: list[float],
    page: int,
    per_page: int,
    version_boost: bool = False,
    exclude_vec: bool = False,
    post_rrf_hook=None,
    filter_by: str | None = None,
    pinned_hits: list[str] | None = None,
    query_by: str | None = None,
    facet_fields: list[str] | None = None,
    embed_model: str | None = None,
    semantic_only: bool = False,
    group_chunks: bool = False,
) -> dict:
    """
    Hybrid search via Typesense multi_search + Reciprocal Rank Fusion.

    ``group_chunks`` (chunked indexes) groups both legs by ``parent_id`` in
    Typesense, so each leg returns up to ``fetch_n`` distinct documents and RRF
    fuses per document — one result per document, and a long page can't crowd
    other documents out of the candidate set.

    Fetches ``per_page * 3`` candidates from both lexical and semantic passes,
    then merges with RRF weights (lexical 0.7, semantic 0.3) before slicing the
    requested page.  Fetching 3× more candidates before slicing avoids the
    page-boundary problem where RRF reordering would otherwise miss relevant docs.

    ``embed_model`` should be the model that produced ``vec`` (pass the
    caller's already-resolved ``meta.embed_model or
    embedding_service.get_current_model()``) — it only affects which semantic
    relevance floor gets applied, see search_relevance.py.

    ``semantic_only=True`` is the "semantic" search mode: the lexical pass is
    skipped entirely and results are ranked by vector similarity alone.
    Editorial boosts, the context hook and pinned hits still apply, and facet
    counts are taken from the vector pass so they describe the returned hits.
    """
    name = collection_name(index_id)
    vec_str = ",".join(str(v) for v in vec)
    client = get_client()
    extra: dict = _exclude_params(exclude_vec)
    fb: dict = {"filter_by": filter_by} if filter_by else {}
    facet_params: dict = {"facet_by": ",".join(facet_fields), "max_facet_values": 100} if facet_fields else {}
    # Typesense hard cap is 250 per page; 3× over-fetch improves RRF recall
    # but must be clamped so we never exceed the limit.
    fetch_n = min(per_page * 3, 250)
    _qb, _qb_weights = _qb_and_weights(query_by or "title,content,aliases")
    # Grouped: both legs return up to fetch_n distinct documents (best chunk
    # each). The vector leg groups its k nearest *chunks*, so k is widened to
    # still yield enough documents when one long page owns many near chunks.
    grp = _group_params(group_chunks)
    k = min(fetch_n * _GROUPED_K_FACTOR, _GROUPED_K_MAX) if group_chunks else fetch_n
    key = chunking.parent_key if group_chunks else (lambda d: d["id"])

    vector_search = {
        "collection": name,
        "q": "*", "query_by": "title",
        "vector_query": f"vec:([{vec_str}], k:{k})",
        "per_page": str(fetch_n), **extra, **fb, **grp,
    }

    def _run_multi_search(qb: str, weights: str) -> dict:
        return client.multi_search.perform({"searches": [
            {
                "collection": name,
                "q": q, "query_by": qb,
                "query_by_weights": weights,
                "per_page": str(fetch_n), **extra, **fb, **facet_params, **grp,
            },
            vector_search,
        ]}, {})

    if semantic_only:
        resp = client.multi_search.perform({"searches": [{**vector_search, **facet_params}]}, {})
        sem_result = flatten_groups((resp.get("results") or [{}])[0])
        # Same shape as the hybrid path below, with an empty lexical leg; the
        # vector pass carries facet_by here, so it stands in for facet counts.
        results = [{}, sem_result]
        lex_result = {"facet_counts": sem_result.get("facet_counts", [])}
    else:
        resp = _run_multi_search(_qb, _qb_weights)
        results = [flatten_groups(r) for r in resp.get("results", [{}, {}])]
        lex_result = results[0]
    # multi_search doesn't raise on a per-sub-search failure — a failed
    # lexical pass just comes back as {"code": ..., "error": ...} with no
    # "hits" key, which would otherwise silently degrade this into a
    # semantic-only search (zero lexical/BM25 contribution to RRF) for any
    # collection created before `aliases` existed in the schema. Retry once
    # without it rather than letting that fail silently.
    if "code" in lex_result and "aliases" in str(lex_result.get("error", "")) and "aliases" in _qb.split(","):
        qb, weights = _qb_and_weights(_drop_field(_qb, "aliases"))
        resp = _run_multi_search(qb, weights)
        results = [flatten_groups(r) for r in resp.get("results", [{}, {}])]
        lex_result = results[0]
    # Relevance floors — see search_relevance.py. Without these, a query with
    # zero genuine matches (a typo-mashed string, an unrelated product name)
    # still fills the result list: the vector leg always returns its
    # k-nearest neighbours regardless of how weak the match actually is, and
    # Typesense's typo-tolerant lexical matching can "hit" on a single
    # incidental word overlap (e.g. a bare number matching a price).
    raw_lex_hits = search_relevance.filter_lexical_hits(lex_result.get("hits", []), q)
    raw_sem_hits = search_relevance.filter_semantic_hits(results[1].get("hits", []), embed_model)
    # Keyed by document (parent) when grouped, so a page whose best lexical and
    # best semantic chunks differ still fuses into one RRF score.
    lex_hits = {key(h["document"]): (rank, h["document"]) for rank, h in enumerate(raw_lex_hits)}
    sem_hits = {key(h["document"]): (rank, h["document"]) for rank, h in enumerate(raw_sem_hits)}
    # Carry facet counts from the lexical pass (facet_by was only applied there)
    _facet_counts = _parse_facet_counts(lex_result.get("facet_counts", []))
    K = 60
    # A lone vector leg gets full weight, matching _rerank_flat's lexical-only
    # scoring, so editorial boosts carry the same relative weight in every mode.
    sem_weight = 1.0 if semantic_only else 0.3
    scores: dict[str, float] = {}
    for did, (rank, _) in lex_hits.items():
        scores[did] = scores.get(did, 0) + 0.7 / (K + rank + 1)
    for did, (rank, _) in sem_hits.items():
        scores[did] = scores.get(did, 0) + sem_weight / (K + rank + 1)
    all_docs = {**{d: doc for d, (_, doc) in lex_hits.items()},
                **{d: doc for d, (_, doc) in sem_hits.items()}}

    # Editorial boosts — shared with the lexical path and catalog._rrf_search.
    apply_editorial_boosts(scores, all_docs, q, is_browse=_is_browse(q))

    # Context hook — caller may pass a callable(scores, all_docs) to apply
    # customer-action-history boosts after all editorial signals are applied.
    # This runs on the full candidate set before page slicing so items near
    # the page boundary can be promoted by personalization signals.
    if post_rrf_hook is not None:
        post_rrf_hook(scores, all_docs)

    # Pinned hits: force specific docs to the top regardless of relevance.
    # Fetch any pinned doc not already in the candidate set (e.g. a doc that is
    # genuinely unrelated to the query and therefore absent from RRF candidates).
    if pinned_hits:
        for _pid in pinned_hits:
            if _pid not in all_docs:
                try:
                    _fetched = client.collections[name].documents[_pid].retrieve()
                    if _fetched:
                        all_docs[_pid] = _fetched
                        scores[_pid] = 0.0
                except Exception:
                    pass
        _pin_base = max(scores.values(), default=0) + 10.0
        for _pos, _pid in enumerate(pinned_hits):
            if _pid in all_docs:
                scores[_pid] = _pin_base + (len(pinned_hits) - _pos)

    ranked = sorted(all_docs.keys(), key=lambda d: scores[d], reverse=True)
    start = (page - 1) * per_page
    page_ids = ranked[start:start + per_page]
    result: dict = {"hits": [{"document": all_docs[d], "score": scores[d],
                               "text_match": int(scores[d] * 100_000)} for d in page_ids],
                    "found": len(ranked),
                    "page": page}
    if _facet_counts:
        result["facet_counts"] = _facet_counts
    return result


def _parse_facet_counts(raw_counts: list) -> dict:
    """Convert Typesense facet_counts list into {field: [{value, count}]} dict."""
    result: dict = {}
    for fc in raw_counts:
        field = fc.get("field_name")
        if field:
            result[field] = [{"value": c["value"], "count": c["count"]} for c in fc.get("counts", [])]
    return result


def get_all_fields(index_id: str) -> list[dict]:
    """Return all fields from the collection schema with their current properties."""
    import logging
    log = logging.getLogger(__name__)
    _SYSTEM = {"id", "vec", "indexed_at", *IMAGE_SYSTEM_FIELDS, *chunking.FIELD_NAMES}
    name = collection_name(index_id)
    try:
        schema = get_client().collections[name].retrieve()
    except Exception:
        # Callers (e.g. update_index_field) treat an empty list the same as
        # "field not in schema", which then surfaces as a misleading 404
        # instead of the real retrieval failure. Log it so that distinction
        # is recoverable from the server logs.
        log.error("get_all_fields: schema retrieve failed for collection=%s", name, exc_info=True)
        return []
    fields = []
    for f in schema.get("fields", []):
        fname = f.get("name", "")
        if fname.startswith("."):
            continue
        ftype = f.get("type", "string")
        fields.append({
            "name":        fname,
            "type":        ftype,
            "facet":       bool(f.get("facet", False)),
            "multi_value": ftype.endswith("[]"),
            "optional":    bool(f.get("optional", False)),
            "system":      fname in _SYSTEM,
        })
    return sorted(fields, key=lambda f: (f["system"], f["name"]))


def update_field_properties(
    index_id: str,
    field_name: str,
    *,
    facet: bool,
    multi_value: bool,
    current_type: str,
) -> None:
    """
    Change facet or multi-value on an existing field via drop + re-add.

    Typesense cannot mutate these properties in-place — the only supported path
    is to drop the field and re-declare it.  Existing document data is preserved
    because Typesense re-indexes it from stored values automatically.

    These two calls are not atomic: if the re-add fails after the drop has
    already succeeded, the field is left missing from the schema until someone
    re-adds it manually. Logged loudly here since that failure mode otherwise
    surfaces later as an unrelated-looking 500 on search.
    """
    import logging
    log = logging.getLogger(__name__)
    name = collection_name(index_id)
    client = get_client()
    # Determine the target type: honour multi_value only for string fields.
    base_type = current_type.rstrip("[]")
    if base_type == "string":
        target_type = "string[]" if multi_value else "string"
    else:
        target_type = current_type  # don't change numeric/bool types

    log.info(
        "Field property update starting: collection=%s field=%s current_type=%s "
        "target_type=%s facet=%s multi_value=%s",
        name, field_name, current_type, target_type, facet, multi_value,
    )
    client.collections[name].update({"fields": [{"name": field_name, "drop": True}]})
    log.info("Field dropped: collection=%s field=%s — re-adding now", name, field_name)
    try:
        client.collections[name].update({"fields": [{
            "name":     field_name,
            "type":     target_type,
            "optional": True,
            "facet":    facet,
        }]})
    except Exception:
        log.error(
            "Field re-add FAILED after drop — field '%s' is now MISSING from "
            "collection '%s' schema and all searches against it will fail until "
            "it is manually re-added (target_type=%s, facet=%s).",
            field_name, name, target_type, facet, exc_info=True,
        )
        raise
    log.info("Field property update complete: collection=%s field=%s", name, field_name)


# ── Synonyms (Typesense ≥ 30: synonym sets) ──────────────────────────────────
#
# Typesense 30 removed per-collection synonyms (/collections/{c}/synonyms).
# Rules now live in top-level *synonym sets* that a collection links to via
# its ``synonym_sets`` field; search applies every linked set automatically.
#
# ISP keeps one set per index, ``isp_<id>_synonyms``, created and linked on the
# first save. Sets already linked to the collection (for example ones Typesense
# migrated from pre-30 synonyms) are still listed, edited in place and
# deletable, so upgrading does not hide existing rules.

def synonym_set_name(index_id: str) -> str:
    """Name of the synonym set ISP owns for an index."""
    return f"{collection_name(index_id)}_synonyms"


def _synonym_rule(item: dict) -> dict:
    """API shape for one rule: ``{id, synonyms, root?}`` (Typesense returns ``root: ""`` for multi-way)."""
    rule = {"id": item["id"], "synonyms": list(item.get("synonyms") or [])}
    if item.get("root"):
        rule["root"] = item["root"]
    return rule


def _linked_synonym_sets(client, coll: str) -> list[str]:
    return list(client.collections[coll].retrieve().get("synonym_sets") or [])


def _synonym_set_items(client, set_name: str) -> list[dict]:
    """All items in a set (``[]`` if the set is gone)."""
    from typesense.exceptions import ObjectNotFound
    try:
        return list(client.synonym_sets[set_name].retrieve().get("items") or [])
    except ObjectNotFound:
        return []


def _set_holding(client, linked: list[str], synonym_id: str) -> str | None:
    """The linked set that already contains ``synonym_id``, if any."""
    for set_name in linked:
        if any(i.get("id") == synonym_id for i in _synonym_set_items(client, set_name)):
            return set_name
    return None


def list_synonyms(index_id: str) -> list[dict]:
    """Return every synonym rule linked to the index's collection (first set wins on duplicate ids)."""
    import logging
    log = logging.getLogger(__name__)
    coll = collection_name(index_id)
    client = get_client()
    try:
        rules: dict[str, dict] = {}
        for set_name in _linked_synonym_sets(client, coll):
            for item in _synonym_set_items(client, set_name):
                rules.setdefault(item["id"], _synonym_rule(item))
        return list(rules.values())
    except Exception:
        log.error("list_synonyms failed: collection=%s", coll, exc_info=True)
        return []


def upsert_synonym(index_id: str, synonym_id: str, synonyms: list[str], root: str | None = None) -> dict:
    """
    Create or update one synonym rule.

    ``root`` unset means multi-way — every listed word is mutually interchangeable
    (e.g. wire = cable = cord). ``root`` set means one-way — searching the root
    also matches the synonyms, but not vice versa (e.g. root "tv" -> synonyms
    ["television", "telly"]).

    An existing rule is updated in whichever linked set holds it; a new rule
    goes into the index's own set, which is created and linked if needed.
    """
    from typesense.exceptions import ObjectNotFound
    coll = collection_name(index_id)
    client = get_client()
    item: dict = {"synonyms": synonyms}
    if root:
        item["root"] = root

    linked = _linked_synonym_sets(client, coll)
    target = _set_holding(client, linked, synonym_id) or synonym_set_name(index_id)
    try:
        saved = client.synonym_sets[target].upsert_item(synonym_id, item)
    except ObjectNotFound:
        # First rule for this index: create the set with it in one write.
        client.synonym_sets[target].upsert({"items": [{"id": synonym_id, **item}]})
        saved = {"id": synonym_id, **item}
    if target not in linked:
        client.collections[coll].update({"synonym_sets": [*linked, target]})
    return _synonym_rule(saved)


def delete_synonym(index_id: str, synonym_id: str) -> bool:
    """Delete one synonym rule from whichever linked set holds it. Returns False if not found or on failure."""
    import logging
    log = logging.getLogger(__name__)
    coll = collection_name(index_id)
    client = get_client()
    try:
        target = _set_holding(client, _linked_synonym_sets(client, coll), synonym_id)
        if target is None:
            return False
        client.synonym_sets[target].delete_item(synonym_id)
        return True
    except Exception:
        log.error("delete_synonym failed: collection=%s synonym_id=%s", coll, synonym_id, exc_info=True)
        return False


def get_facet_fields(index_id: str) -> list[str]:
    """Return names of all fields marked facet=True in the collection schema."""
    name = collection_name(index_id)
    try:
        schema = get_client().collections[name].retrieve()
        return [f["name"] for f in schema.get("fields", []) if f.get("facet")]
    except Exception:
        return []


def get_facets(index_id: str, facet_fields: list[str]) -> dict:
    """
    Return facet value counts for an ISP-managed collection.

    Uses per_page=0 so Typesense computes counts without returning documents.
    Returns {field: [{value, count}, ...]} sorted by count descending.
    """
    name = collection_name(index_id)
    try:
        result = get_client().collections[name].documents.search({
            "q": "*",
            "query_by": "title",
            "facet_by": ",".join(facet_fields),
            "per_page": 0,
            "max_facet_values": 100,
        })
    except Exception:
        return {}
    facets: dict = {}
    for fc in result.get("facet_counts", []):
        field = fc.get("field_name")
        if field:
            facets[field] = [
                {"value": c["value"], "count": c["count"]}
                for c in fc.get("counts", [])
            ]
    return facets


def get_field_occurrence_ratio(index_id: str, filter_by: str, facet_field: str) -> tuple[int, float]:
    """
    Among documents matching `filter_by`, what fraction have `facet_field`
    populated -- e.g. "of this category's products, how many actually name a
    compatible device?" Returns (matched_doc_count, ratio) with ratio in
    [0, 1]; (0, 0.0) if the filter matches nothing or the request fails.

    Counts each matching document once, by fetching up to 250 of them
    (Typesense's per-page cap) with only `facet_field` included and checking
    presence directly, rather than summing facet_counts[].counts[].count --
    that sum counts (document, value) pairs, not documents, and badly
    OVERcounts a field where populated documents hold several values each
    (20 of 100 products each listing 5 compatible devices sums to 100,
    reading as 100% coverage via that method when the true, per-document
    figure is 20%). Typesense has no native "field is non-empty" filter to
    push this count entirely server-side (confirmed: compatible_devices:!=[]
    and :!=null both silently match every document, filter ignored) -- for
    a category with more than 250 documents this is a sample over the first
    page rather than an exact count, an accepted trade-off for staying one
    cheap request instead of paginating the whole category.
    """
    name = collection_name(index_id)
    try:
        result = get_client().collections[name].documents.search({
            "q": "*",
            "filter_by": filter_by,
            "per_page": 250,
            "include_fields": f"id,{facet_field}",
        })
    except Exception:
        return 0, 0.0
    found = result.get("found", 0)
    hits = result.get("hits", [])
    if not found or not hits:
        return found, 0.0
    populated = sum(1 for h in hits if h.get("document", {}).get(facet_field))
    return found, populated / len(hits)


def get_boost_rule_fields(index_id: str) -> list[str]:
    """
    Return a filtered list of field names from the Typesense collection schema
    suitable for use in boost rule criteria.

    Strips internal/system fields that have no merchandising meaning.
    """
    _SKIP = {
        "id", "vec", "indexed_at", "metadata", "content", "url",
        "is_featured", "popularity", "version_score", "in_stock", "price",
        "boost_queries_equal", "boost_queries_contains",
        "images", "skus", "color_options", "aliases", "tags",
        *IMAGE_SYSTEM_FIELDS,
    }
    name = collection_name(index_id)
    try:
        schema = get_client().collections[name].retrieve()
    except Exception:
        return []
    fields = []
    for f in schema.get("fields", []):
        fname = f.get("name", "")
        ftype = f.get("type", "")
        if fname in _SKIP or fname.startswith(".") or ftype.startswith("float"):
            continue
        fields.append(fname)
    return sorted(fields)


_SEARCH_TERM_FIELD = "__search_term__"


def _check_criterion(c: dict, doc: dict, doc_meta: dict, query: str) -> bool:
    """Return True when a single criterion matches the document or query."""
    import re as _re
    field    = c.get("field", "")
    operator = c.get("operator", "equals")
    value    = c.get("value", "")

    if field == _SEARCH_TERM_FIELD:
        raw = query
    else:
        raw = doc.get(field)
        if raw is None:
            raw = doc_meta.get(field)
        if raw is None:
            return False

    doc_val = str(raw).lower()
    val     = value.lower()
    if operator == "equals":
        return doc_val == val
    elif operator == "contains":
        return val in doc_val
    elif operator == "regex":
        try:
            return bool(_re.search(value, str(raw), _re.IGNORECASE))
        except _re.error:
            return False
    return False


def _parse_meta(doc: dict) -> dict:
    import json as _json
    raw = doc.get("metadata")
    if isinstance(raw, str):
        try:
            return _json.loads(raw)
        except Exception:
            return {}
    return raw if isinstance(raw, dict) else {}


def apply_boost_rules(scores: dict, all_docs: dict, rules: list[dict], query: str = "") -> None:
    """
    Apply operator-defined boost rules to the scored candidate set.

    Each rule has two sections:
    - ``trigger``: ALL criteria must match (AND). May include ``__search_term__``.
    - ``targets``: ANY criterion must match (OR). Selects which documents get boosted.

    Rules whose trigger contains ``__search_term__`` only fire when there is an
    active search query; rules without it only fire during browse (empty query).

    If ``targets`` is empty, all documents passing the trigger receive the boost.
    Boost values are clamped to +1.00 regardless of the stored value.
    """
    is_search = bool(query.strip())
    for rule in rules:
        if not rule.get("enabled", True):
            continue
        boost   = min(float(rule.get("boost", 0.0)), 1.0)
        trigger = rule.get("trigger", [])
        targets = rule.get("targets", [])
        if not trigger or boost == 0.0:
            continue
        has_query_criterion = any(c.get("field") == _SEARCH_TERM_FIELD for c in trigger)
        # Search-term rules fire on search only; field-only rules fire on browse only.
        if has_query_criterion != is_search:
            continue
        for did, doc in all_docs.items():
            meta = _parse_meta(doc)
            # All trigger criteria must match (AND).
            if not all(_check_criterion(c, doc, meta, query) for c in trigger):
                continue
            # At least one target must match (OR); empty targets = boost everything.
            if targets and not any(_check_criterion(c, doc, meta, query) for c in targets):
                continue
            scores[did] = scores.get(did, 0.0) + boost


def _full_doc_field_params(exclude_vec: bool) -> dict:
    """
    Search params that return every stored field (optionally minus ``vec``).

    ``include_fields="*"`` is only a wildcard on newer Typesense releases; on 0.25.x
    it silently returns just the schema-declared fields, dropping every
    dynamically-indexed field.  Omitting ``include_fields`` returns all fields on
    every version.
    """
    return _exclude_params(exclude_vec)


def list_documents(index_id: str, page: int, per_page: int,
                   exclude_vec: bool = False, filter_by: str | None = None) -> dict:
    """Paginated document listing for an ISP-managed collection, sorted by most recently indexed.

    ``filter_by`` narrows the listing (e.g. ``source_type:=manual`` for manually
    entered documents only). A chunked document is listed once, by its first
    chunk (which carries ``chunk_count``).
    """
    params: dict = {
        "q": "*", "query_by": "title",
        "sort_by": "indexed_at:desc",
        "page": page, "per_page": per_page,
        "filter_by": chunking.heads_only(filter_by),
        **_full_doc_field_params(exclude_vec),
    }
    docs = get_client().collections[collection_name(index_id)].documents
    try:
        return docs.search(params)
    except Exception as e:
        if "chunk_tail" not in str(e):      # collection predates the chunk fields
            raise
        if filter_by:
            params["filter_by"] = filter_by
        else:
            params.pop("filter_by")
        return docs.search(params)


def upsert_document(index_id: str, doc: dict) -> str | None:
    """Upsert one document into an ISP-managed collection.

    Returns None on success, or Typesense's rejection message so the caller can
    show the operator why (e.g. a value that does not match the field type).
    """
    results = get_client().collections[collection_name(index_id)].documents.import_(
        [doc], {"action": "upsert"},
    )
    r = results[0] if results else {"success": False, "error": "no response from Typesense"}
    return None if r.get("success") else str(r.get("error") or "upsert failed")


def delete_document(index_id: str, doc_id: str) -> bool:
    """Delete one document from an ISP-managed collection. Missing docs count as deleted."""
    import typesense.exceptions
    try:
        get_client().collections[collection_name(index_id)].documents[doc_id].delete()
        return True
    except typesense.exceptions.ObjectNotFound:
        return True
    except Exception:
        import logging
        logging.getLogger(__name__).error(
            "delete_document failed: index_id=%s doc_id=%s", index_id, doc_id, exc_info=True,
        )
        return False


# ── External collection support ───────────────────────────────────────────────

def list_all_collections() -> list[dict]:
    """Return all Typesense collections with name + num_documents."""
    try:
        return get_client().collections.retrieve()
    except Exception:
        return []


def list_documents_external(
    col: str,
    filter_by: str,
    query_by: str,
    page: int,
    per_page: int,
    exclude_vec: bool = False,
) -> dict:
    """Paginated document listing from an external (non-ISP) Typesense collection."""
    params: dict = {
        "q": "*",
        "query_by": query_by or "display",
        "sort_by": "popularity:desc",
        "page": page,
        "per_page": per_page,
        **_full_doc_field_params(exclude_vec),
    }
    if filter_by:
        params["filter_by"] = filter_by
    return get_client().collections[col].documents.search(params)


def search_external(
    col: str,
    q: str,
    filter_by: str,
    query_by: str,
    vec: list[float] | None,
    page: int,
    per_page: int,
    exclude_vec: bool = False,
    post_rrf_hook=None,
) -> dict:
    """
    Search an external Typesense collection with optional hybrid RRF.

    If ``vec`` is provided the function issues a ``multi_search`` (lexical + semantic)
    and merges via RRF.  Without a vector it falls back to a single lexical search.
    ``filter_by`` is applied to both passes so external source isolation is preserved.
    """
    qb = query_by or "display"
    field_params = _full_doc_field_params(exclude_vec)
    params: dict = {
        "q": q or "*",
        "query_by": qb,
        "num_typos": 2,
        "page": page,
        "per_page": per_page,
        **field_params,
    }
    if filter_by:
        params["filter_by"] = filter_by
    if vec:
        vec_str = ",".join(str(v) for v in vec)
        fetch_n = min(per_page * 3, 250)
        lex_params = {**params, "per_page": str(fetch_n)}
        sem_params = {
            "collection": col,
            "q": "*",
            "query_by": qb,
            "vector_query": f"vec:([{vec_str}], k:{fetch_n})",
            "per_page": str(fetch_n),
            **field_params,
        }
        if filter_by:
            sem_params["filter_by"] = filter_by
        resp = get_client().multi_search.perform({"searches": [
            {"collection": col, **lex_params},
            sem_params,
        ]}, {})
        results = resp.get("results", [{}, {}])
        lex_hits = {h["document"]["id"]: (rank, h["document"]) for rank, h in enumerate(results[0].get("hits", []))}
        sem_hits = {h["document"]["id"]: (rank, h["document"]) for rank, h in enumerate(results[1].get("hits", []))}
        K = 60
        scores: dict[str, float] = {}
        for did, (rank, _) in lex_hits.items():
            scores[did] = scores.get(did, 0) + 0.7 / (K + rank + 1)
        for did, (rank, _) in sem_hits.items():
            scores[did] = scores.get(did, 0) + 0.3 / (K + rank + 1)
        all_docs = {**{d: doc for d, (_, doc) in lex_hits.items()},
                    **{d: doc for d, (_, doc) in sem_hits.items()}}
        if post_rrf_hook is not None:
            post_rrf_hook(scores, all_docs)
        ranked = sorted(all_docs.keys(), key=lambda d: scores[d], reverse=True)
        start = (page - 1) * per_page
        page_ids = ranked[start:start + per_page]
        return {"hits": [{"document": all_docs[did], "score": scores[did],
                          "text_match": int(scores[did] * 100_000)} for did in page_ids],
                "found": len(ranked), "page": page}
    return get_client().collections[col].documents.search(params)


def update_document_fields(col_name: str, doc_id: str, fields: dict) -> bool:
    """
    Partially update specific fields on a document without touching the rest.

    Uses Typesense ``action=update`` import which only overwrites the supplied keys.
    Returns True if the update was acknowledged successfully.
    """
    try:
        results = get_client().collections[col_name].documents.import_(
            [{**fields, "id": doc_id}],
            {"action": "update"},
        )
        return bool(results and results[0].get("success"))
    except Exception:
        import logging
        logging.getLogger(__name__).error(
            "update_document_fields failed: collection=%s doc_id=%s fields=%s",
            col_name, doc_id, list(fields.keys()), exc_info=True,
        )
        return False


def retrieve_document(col_name: str, doc_id: str) -> dict | None:
    """Fetch a single document by id from a named collection. Returns None if not found."""
    try:
        return get_client().collections[col_name].documents[doc_id].retrieve()
    except Exception as e:
        import logging
        import typesense.exceptions
        log = logging.getLogger(__name__)
        if isinstance(e, typesense.exceptions.ObjectNotFound):
            log.debug("retrieve_document: not found: collection=%s doc_id=%s", col_name, doc_id)
        else:
            # Callers treat None as "not found" — a non-404 failure here (auth,
            # connectivity, bad collection name) is otherwise indistinguishable
            # from a genuinely missing document.
            log.error("retrieve_document failed: collection=%s doc_id=%s", col_name, doc_id, exc_info=True)
        return None


def delete_by_filter(index_id: str, filter_by: str) -> int:
    """Delete the records of an ISP-managed collection matching ``filter_by``.

    Unlike ``delete_from_collection`` this raises on failure, for callers that
    must not continue (e.g. remove a source record) while matching chunks stay
    searchable.
    """
    result = get_client().collections[collection_name(index_id)].documents.delete(
        {"filter_by": filter_by},
    )
    return result.get("num_deleted", 0)


def delete_from_collection(col_name: str, filter_by: str) -> int:
    """Delete documents matching filter_by from any named collection."""
    try:
        params: dict = {}
        if filter_by:
            params["filter_by"] = filter_by
        result = get_client().collections[col_name].documents.delete(params)
        return result.get("num_deleted", 0)
    except Exception:
        import logging
        logging.getLogger(__name__).error(
            # A caller cannot distinguish this from "filter matched 0 documents",
            # so a delete can silently no-op while looking like it succeeded.
            "delete_from_collection failed: collection=%s filter_by=%s", col_name, filter_by, exc_info=True,
        )
        return 0


def upsert_to_collection(col_name: str, docs: list[dict]) -> int:
    """Upsert documents into any named Typesense collection."""
    if not docs:
        return 0
    results = get_client().collections[col_name].documents.import_(docs, {"action": "upsert"})
    return sum(1 for r in results if r.get("success"))


def fetch_documents_in_scope(col: str, doc_ids: list[str], scope_filter: str, query_by: str) -> list[dict]:
    """
    Fetch ``doc_ids`` from ``col`` that also match ``scope_filter`` (an external
    index's filter_by), in ``doc_ids`` order. Ids outside the scope are dropped,
    so a caller can't read documents of another index sharing the collection.
    """
    if not doc_ids:
        return []
    ids = ",".join(f"`{i.replace('`', '')}`" for i in doc_ids)
    filter_by = f"id:[{ids}]" + (f" && ({scope_filter})" if scope_filter else "")
    try:
        raw = get_client().collections[col].documents.search({
            "q": "*", "query_by": query_by, "filter_by": filter_by,
            "per_page": len(doc_ids), "exclude_fields": "vec",
        })
    except Exception:
        import logging
        logging.getLogger(__name__).error(
            "fetch_documents_in_scope failed: collection=%s", col, exc_info=True,
        )
        return []
    by_id = {h["document"].get("id"): h["document"] for h in raw.get("hits", [])}
    return [by_id[i] for i in doc_ids if i in by_id]


def count_external(col: str, filter_by: str) -> int:
    """Return the number of documents in an external collection matching the filter (0 on error)."""
    try:
        params: dict = {"q": "*", "query_by": "display", "per_page": 1}
        if filter_by:
            params["filter_by"] = filter_by
        return get_client().collections[col].documents.search(params).get("found", 0)
    except Exception:
        import logging
        logging.getLogger(__name__).error(
            "count_external failed: collection=%s filter_by=%s", col, filter_by, exc_info=True,
        )
        return 0


# ── Search suggestions collection ────────────────────────────────────────────

def ensure_suggestions_collection() -> None:
    """
    Create the ``search_suggestions`` Typesense collection if it does not already exist.

    Called once at startup.  Idempotent — swallows ObjectAlreadyExists so repeated
    restarts are safe.  ``popularity`` is the default sort so the most-searched terms
    surface first before any boost overrides are applied.
    """
    import typesense.exceptions
    try:
        get_client().collections.create({
            "name": "search_suggestions",
            "fields": [
                {"name": "id",             "type": "string"},
                {"name": "query",          "type": "string"},
                {"name": "popularity",     "type": "int32"},
                {"name": "boost",          "type": "int32"},
                {"name": "type",           "type": "string"},
                {"name": "category",       "type": "string", "optional": True},
                # Link-mode fields — all optional so existing documents are unaffected.
                {"name": "mode",           "type": "string", "optional": True},
                {"name": "url",            "type": "string", "optional": True},
                {"name": "featured_doc_ids","type": "string[]", "optional": True},
                # Owning index (services/infra/suggestion_scope.py); global entries have none.
                {"name": "index_id",       "type": "string", "optional": True},
            ],
            "default_sorting_field": "popularity",
        })
    except typesense.exceptions.ObjectAlreadyExists:
        pass


def upsert_suggestions(entries: list[dict]) -> int:
    """
    Batch-upsert suggestion dicts into the ``search_suggestions`` collection.

    Each entry must include ``id``, ``query``, ``popularity`` (int), ``boost`` (int),
    ``type`` (str), and optionally ``category`` (str).  Follows the same upsert pattern
    as ``upsert_to_collection`` — full replacement on conflict keyed by ``id``.
    Returns the count of entries reported as successful by Typesense.
    """
    if not entries:
        return 0
    results = get_client().collections["search_suggestions"].documents.import_(
        entries, {"action": "upsert"}
    )
    return sum(1 for r in results if r.get("success"))


def get_suggestions(q: str, category: str | None, limit: int, index_id: str | None = None) -> list[dict]:
    """
    Prefix-search the ``search_suggestions`` collection and return shaped results.

    ``index_id`` returns that index's own entries only (see
    services/infra/suggestion_scope.py) — never another index's, and never an
    ownerless entry written before scoping, which could belong to any index
    sharing the label. An empty list lets the caller fall back to the index's
    own product titles.

    Without ``index_id``, ``category`` triggers a tie-breaking eval expression so
    category-matched entries float above generic results while still respecting
    boost and popularity signals.
    Returns a list of dicts with ``text``, ``type``, ``popularity``, ``boosted``,
    and optionally ``category``.
    """
    if index_id:
        return [_shape_suggestion(d) for d in
                _suggestion_docs(q, limit, "boost:desc,popularity:desc", _index_filter(index_id))]

    if category:
        sort_by = f"boost:desc,_eval(category:={category}):desc,popularity:desc"
        # Hard-filter to this category's catalog suggestions OR global query-frequency
        # entries (type=query have no category). Without this, suggestions seeded from
        # other indexes (e.g. account, devices) bleed through on shared prefix matches.
        filter_by = f"category:={category} || type:=query"
    else:
        sort_by = "boost:desc,popularity:desc"
        filter_by = None
    return [_shape_suggestion(d) for d in _suggestion_docs(q, limit, sort_by, filter_by)]


def _index_filter(index_id: str) -> str:
    """Filter for one index's suggestions (same form as suggestion_scope.index_filter)."""
    return "index_id:=`" + index_id.replace("`", "") + "`"


def _suggestion_docs(q: str, limit: int, sort_by: str, filter_by: str | None) -> list[dict]:
    params: dict = {
        "q": q,
        "query_by": "query",
        "prefix": "true",
        "num_typos": "1",
        "per_page": str(limit),
        "sort_by": sort_by,
        # id is included (no exclude_fields) so callers can use it for update calls.
    }
    if filter_by:
        params["filter_by"] = filter_by
    try:
        raw = get_client().collections["search_suggestions"].documents.search(params)
    except Exception:
        return []
    return [hit.get("document", {}) for hit in raw.get("hits", [])]


def _shape_suggestion(doc: dict) -> dict:
    entry: dict = {
        "id":         doc.get("id", ""),
        "text":       doc.get("query", ""),
        "type":       doc.get("type", ""),
        "popularity": doc.get("popularity", 0),
        # boost > 0 means an operator manually promoted this suggestion
        "boosted":    (doc.get("boost") or 0) > 0,
    }
    if doc.get("category"):
        entry["category"] = doc["category"]
    # Forward link-mode fields when present — omitted keys mean "not set".
    if doc.get("mode"):            entry["mode"] = doc["mode"]
    if doc.get("url"):             entry["url"] = doc["url"]
    if doc.get("featured_doc_ids"): entry["featured_doc_ids"] = doc["featured_doc_ids"]
    return entry


def get_featured_doc_ids_for_query(q: str, index_id: str | None = None) -> list[str]:
    """
    Return featured_doc_ids for an exact query match in search_suggestions.

    Used by the search endpoint to auto-pin docs when the user's search term
    matches a suggestion that has featured_doc_ids configured.  Returns [] when
    no match is found or the collection is unavailable.

    ``index_id`` looks only at that index's suggestions: document ids can repeat
    across collections, and another index's matching suggestion would otherwise
    pin the wrong documents or hide this index's own pins.
    """
    params: dict = {
        "q": q.lower().strip(),
        "query_by": "query",
        "num_typos": "0",
        "per_page": "1",
    }
    if index_id:
        params["filter_by"] = _index_filter(index_id)
    try:
        raw = get_client().collections["search_suggestions"].documents.search(params)
        hits = raw.get("hits", [])
        if hits:
            doc = hits[0].get("document", {})
            if doc.get("query", "").strip().lower() == q.lower().strip():
                return doc.get("featured_doc_ids") or []
    except Exception:
        pass
    return []


def list_suggestions_by_category(category: str | None, q: str, page: int, per_page: int,
                                 index_id: str | None = None) -> dict:
    """
    Paginated suggestion listing for the admin UI.

    With ``index_id``, lists that index's own entries only (ownerless entries
    from before per-index scoping are not shown: they could belong to any index
    sharing the label; re-seeding replaces them). Otherwise filters by category
    when provided; returns all suggestions otherwise.
    Sorted by boost then popularity so high-priority entries always appear first.
    Returns ``{"hits": [...], "found": int}``.
    """
    if index_id:
        return _list_suggestions(None, q, page, per_page, _index_filter(index_id))
    return _list_suggestions(category, q, page, per_page, None)


def _list_suggestions(category: str | None, q: str, page: int, per_page: int, filter_by: str | None) -> dict:
    params: dict = {
        "q": q or "*",
        "query_by": "query",
        "sort_by": "boost:desc,popularity:desc",
        "page": page,
        "per_page": per_page,
    }
    if filter_by:
        params["filter_by"] = filter_by
    elif category:
        params["filter_by"] = f"category:={category}"
    try:
        raw = get_client().collections["search_suggestions"].documents.search(params)
    except Exception:
        return {"hits": [], "found": 0}
    # Flatten to plain document dicts — all fields (including mode, url,
    # featured_doc_id) pass through automatically since they live on the document.
    return {"hits": [h.get("document", {}) for h in raw.get("hits", [])],
            "found": raw.get("found", 0)}


def fetch_catalog_boost_map(category: str) -> dict[str, int]:
    """
    Return {suggestion_id: boost} for every type=catalog entry in a category.

    Called by the seeder before it deletes and re-seeds catalog suggestions so that
    operator boost values survive the refresh cycle.  Paginates until all entries
    are collected (Typesense hard cap is 250 per page).
    """
    result: dict[str, int] = {}
    page = 1
    while True:
        try:
            raw = get_client().collections["search_suggestions"].documents.search({
                "q": "*",
                "query_by": "query",
                "filter_by": f"type:=catalog && category:={category}",
                "per_page": 250,
                "page": page,
                "include_fields": "id,boost",
            })
        except Exception:
            break
        hits = raw.get("hits", [])
        for hit in hits:
            doc = hit.get("document", {})
            if doc.get("id"):
                result[doc["id"]] = int(doc.get("boost") or 0)
        if len(hits) < 250:
            break
        page += 1
    return result


def update_suggestion(suggestion_id: str, fields: dict) -> bool:
    """
    Partially update arbitrary fields on a single suggestion document.

    ``fields`` may include any combination of boost, mode, url, featured_doc_id.
    Typesense partial-update semantics mean omitted keys are left unchanged.
    Returns True on success, False if Typesense raises (e.g. document not found).
    """
    try:
        get_client().collections["search_suggestions"].documents[suggestion_id].update(fields)
        return True
    except Exception:
        import logging
        logging.getLogger(__name__).error(
            "update_suggestion failed: suggestion_id=%s fields=%s", suggestion_id, fields, exc_info=True,
        )
        return False


def update_suggestion_boost(suggestion_id: str, boost: int) -> bool:
    """
    Thin backwards-compatible wrapper around ``update_suggestion`` for boost-only updates.

    Kept so existing callers that only need to change boost do not need to change.
    """
    return update_suggestion(suggestion_id, {"boost": boost})


def delete_suggestion(suggestion_id: str) -> bool:
    """Hard-delete a suggestion by id. Returns True on success, False on exception."""
    try:
        get_client().collections["search_suggestions"].documents[suggestion_id].delete()
        return True
    except Exception:
        return False


# ── Image search ─────────────────────────────────────────────────────────────
# Product-image vectors live in ``img_vec``, separate from the text ``vec`` so
# the image model and dimension can change independently of text search.


def ensure_img_vec_field(index_id: str, dim: int) -> None:
    """
    Make sure the collection has ``img_vec`` with ``dim`` dimensions and the
    ``img_ok`` flag. A vector field with a different dimension (image model
    changed) is dropped and re-added.
    """
    col = get_client().collections[collection_name(index_id)]
    fields = {f["name"]: f for f in col.retrieve().get("fields", [])}
    current = fields.get(IMG_VEC_FIELD)
    add: list[dict] = []
    if not (current and int(current.get("num_dim") or 0) == dim):
        if current:
            col.update({"fields": [{"name": IMG_VEC_FIELD, "drop": True}]})
        add.append({"name": IMG_VEC_FIELD, "type": "float[]", "num_dim": dim, "optional": True})
    if IMG_OK_FIELD not in fields:
        add.append({"name": IMG_OK_FIELD, "type": "bool", "optional": True})
    if add:
        col.update({"fields": add})


def export_documents(index_id: str, include_fields: list[str] | None,
                     filter_by: str | None = None) -> list[dict]:
    """Export documents (only ``include_fields``; None = every field) from an ISP-managed collection."""
    params: dict = {"include_fields": ",".join(include_fields)} if include_fields else {}
    if filter_by:
        params["filter_by"] = filter_by
    raw = get_client().collections[collection_name(index_id)].documents.export(params)
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def update_documents(index_id: str, docs: list[dict]) -> int:
    """Partially update documents (``action=update``). Returns the number updated."""
    if not docs:
        return 0
    results = get_client().collections[collection_name(index_id)].documents.import_(
        docs, {"action": "update"},
    )
    return sum(1 for r in results if r.get("success"))


# Closest products an image search can return (and page through).
IMAGE_SEARCH_K = 120


def search_by_image_vec(index_id: str, vec: list[float], page: int, per_page: int,
                        filter_by: str | None = None) -> dict:
    """
    Nearest-neighbour search on ``img_vec``. Hits carry ``vector_distance``
    (cosine distance: 0 = identical). Sent through multi_search so the
    1024-float vector travels in the request body, not the URL.

    Always asks for the ``IMAGE_SEARCH_K`` closest products, so ``found`` is the
    same on every page and storefront pagination works; pages past it are empty.

    Only docs flagged ``img_ok:true`` are candidates (the filter runs before the
    nearest-neighbour step, so paging stays correct). Collections indexed before
    the flag existed have no ``img_ok`` field; they are searched unfiltered until
    images are re-indexed.
    """
    def run(filters: list[str]) -> dict:
        search: dict = {
            "collection": collection_name(index_id),
            "q": "*", "query_by": "title",
            "vector_query": f"{IMG_VEC_FIELD}:([{','.join(str(v) for v in vec)}], k:{IMAGE_SEARCH_K})",
            "page": page, "per_page": per_page,
            "exclude_fields": f"vec,{IMG_VEC_FIELD}",
        }
        if filters:
            search["filter_by"] = " && ".join(filters)
        resp = get_client().multi_search.perform({"searches": [search]}, {})
        return (resp.get("results") or [{}])[0]

    user = [f"({filter_by})"] if filter_by else []
    result = run([f"{IMG_OK_FIELD}:true", *user])
    if "error" in result and IMG_OK_FIELD in str(result["error"]):
        result = run(user)                                  # legacy: no img_ok field yet
    if "error" in result:
        raise RuntimeError(f"Typesense image search failed: {result['error']}")
    return result
