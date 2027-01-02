# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Text search over one index: hybrid, semantic or lexical, with filters,
personalisation, boost rules, the learned query boost and pinned hits.

``run_search`` takes an already-resolved ``IndexMeta`` and has no HTTP
concerns, so any caller can use it: the /search routers today, and pipelines
that search several sources later. External indexes delegate to
``ts.search_external`` (RRF scoped to the index's filter); ISP-managed indexes
use ``ts.search_with_vec`` / ``ts.search_documents``.

Typesense's client is synchronous, so its calls run in worker threads: a slow
search never blocks the event loop, and callers that search several indexes
at once (pipelines) really do run them in parallel.

Query embeddings come from the two-tier cache (LRU → Redis) in
``embedding_service``, so repeated identical queries do not call the provider.
"""
from __future__ import annotations

import asyncio

from isp.models import IndexMeta, SearchRequest
from isp.services.domain import chunking
from isp.services.domain.external_results import wrap_external_results
from isp.services.domain.query_boost import serving as query_boost
from isp.services.domain.context_service import (
    SearchContext, build_context, context_boost, fetch_preference_vector,
)
from isp.services.domain.settings_service import (
    get_customer_context_enabled,
    get_cc_vector_blending_enabled,
    get_cc_affinity_boost_enabled,
    get_cc_viewed_penalty_enabled,
)
from isp.services.infra import embedding_service
from isp.services.infra import typesense_client as ts

# System fields that are facetable in the schema but carry no filtering value for
# the UI: source_type, and the chunking fields (parent_id is a facet only so
# Typesense can group a page's chunks).
FACET_EXCLUDE = frozenset({"source_type", *chunking.FIELD_NAMES})

# Typesense's hard cap per page.
_FILTER_BATCH = 250
# For browse (empty-query) + filter/sort, paginate Typesense up to this many
# pages so the full item set is visible before filter/sort is applied.
# 4 × 250 = 1 000 items — enough for the current catalog (~560 accessories).
_MAX_BROWSE_PAGES = 4


async def run_search(meta: IndexMeta, req: SearchRequest, *, exclude_vec: bool = False) -> dict:
    """
    Search one index and return the raw Typesense-shaped result
    (``hits``, ``found``, ``page``, and ``facet_counts`` when facets apply).

    ``exclude_vec`` strips the embedding field from returned documents.
    """
    mode = req.mode or "hybrid"
    effective_model = meta.embed_model or embedding_service.get_current_model()

    # q="*" is the Typesense wildcard meaning "return all documents" — treat it
    # identically to an empty query for every personalisation and mode decision.
    is_browse = not req.q.strip() or req.q.strip() == "*"

    # Auto-apply pinned hits: if the caller didn't supply them and the query
    # exactly matches a suggestion with featured_doc_ids, use those.
    pinned = list(req.pinned_hits) if req.pinned_hits else []
    if not pinned and not is_browse:
        pinned = await asyncio.to_thread(ts.get_featured_doc_ids_for_query, req.q.strip(), meta.id)

    # Build customer context from action history.  The master switch must be on;
    # individual feature flags then gate vector blending, affinity boosts, and
    # the viewed-item penalty independently (useful for A/B testing).
    ctx: SearchContext | None = None
    ctx_hook = None
    if req.action_history and get_customer_context_enabled():
        ctx = build_context(
            [a.model_dump() for a in req.action_history],
            affinity_dims=meta.affinity_dimensions or None,
        )

        # All personalisation signals apply only when browsing (no query or q="*").
        # Explicit search expresses intent that must not be overridden by prior behaviour.
        _apply_affinity = get_cc_affinity_boost_enabled() and is_browse
        _apply_penalty  = get_cc_viewed_penalty_enabled()  and is_browse

        if _apply_affinity or _apply_penalty:
            _affinity_dims  = meta.affinity_dimensions if _apply_affinity else []
            _viewed_policy  = meta.viewed_item_policy

            def ctx_hook(scores: dict, all_docs: dict) -> None:
                for did, doc in all_docs.items():
                    scores[did] = scores.get(did, 0.0) + context_boost(
                        doc, ctx,
                        affinity_dims=_affinity_dims,
                        apply_viewed_penalty=_apply_penalty,
                        viewed_item_policy=_viewed_policy,
                    )

    # Boost rules — per-rule gate inside apply_boost_rules:
    # rules with __search_term__ criterion fire on search; field-only rules fire on browse.
    _boost_rules = meta.boost_rules or []
    if _boost_rules:
        _rules = _boost_rules
        _query = req.q
        _prev_hook = ctx_hook
        if _prev_hook:
            def ctx_hook(scores: dict, all_docs: dict) -> None:  # noqa: F811
                _prev_hook(scores, all_docs)
                ts.apply_boost_rules(scores, all_docs, _rules, query=_query)
        else:
            def ctx_hook(scores: dict, all_docs: dict) -> None:  # noqa: F811
                ts.apply_boost_rules(scores, all_docs, _rules, query=_query)

    # Learned query boost (Case B, services/domain/query_boost). Returns {} on
    # browse or when no model is trained. Embedding is only offered in
    # hybrid/semantic mode, where the query is embedded anyway (cache hit).
    _qb_embed = None
    if mode in ("hybrid", "semantic"):
        async def _qb_embed(text: str) -> list[float]:
            return await embedding_service.embed_query(text, model=effective_model)
    _learned = await query_boost.resolve(meta.id, req.q, embed_model=effective_model, embed=_qb_embed)
    ctx_hook = query_boost.chain_hooks(ctx_hook, query_boost.make_hook(_learned, q=req.q))

    # Build query_by from field_config searchable entries (title+content+aliases always
    # included — aliases holds the manufacturer+model composite string generated by
    # catalog_mapper.js, e.g. "apple watch series 11 46mm", and disambiguates model
    # variants that share near-identical title/content text, such as case-size siblings).
    # Guard: only string/string[] types are valid in Typesense query_by — bool/int/float
    # fields silently stored with searchable=True (e.g. via direct DB edits) must be skipped.
    _extra_qb = [
        fc["name"] for fc in (meta.field_config or [])
        if fc.get("searchable")
        and fc["name"] not in {"title", "content", "aliases"}
        and fc.get("type", "string").startswith("string")
    ]
    ts_query_by: str | None = "title,content,aliases" + ("," + ",".join(_extra_qb) if _extra_qb else "")

    # Derive facet_by dynamically from schema — no hardcoding
    ts_facet_fields: list[str] = [
        f for f in await asyncio.to_thread(ts.get_facet_fields, meta.id)
        if f not in FACET_EXCLUDE
    ] if not meta.is_external else []

    ts_filter: str | None = None
    if not meta.is_external:
        # Backtick-quoting is required for string facet values but Typesense rejects it
        # on numeric fields ("invalid comparator") — only quote fields whose schema type
        # is a string type; numeric/bool values are emitted bare.
        _field_types = {f["name"]: f["type"] for f in await asyncio.to_thread(ts.get_all_fields, meta.id)}
        _parts = []
        for field, values in (req.filters or {}).items():
            if not values:
                continue
            _is_string = _field_types.get(field, "string").startswith("string")
            _vals = ",".join(f"`{v}`" for v in values) if _is_string else ",".join(str(v) for v in values)
            _parts.append(f"{field}:=[{_vals}]")
        if _parts:
            ts_filter = " && ".join(_parts)

    has_ctx_sort = bool(ctx_hook)

    # Personalised browse needs to see the full item set so the hook can
    # promote affinity items that Typesense would otherwise bury on later pages.
    # Native filter_by keeps the candidate set scoped (e.g. only Headphones),
    # so we paginate through Typesense pages only within the filtered set.
    need_full_scan = has_ctx_sort and is_browse and not meta.is_external

    if need_full_scan:
        all_hits: list = []
        last_raw: dict = {}
        first_facets = None
        for _p in range(1, _MAX_BROWSE_PAGES + 1):
            _raw = await asyncio.to_thread(ts.search_documents, meta.id, req.q, "lexical", _p, _FILTER_BATCH,
                                       exclude_vec=exclude_vec, filter_by=ts_filter,
                                       query_by=ts_query_by,
                                       facet_fields=ts_facet_fields if _p == 1 else None,
                                       group_chunks=chunking.is_applied(meta.chunking))
            last_raw = _raw
            if _p == 1:
                first_facets = _raw.get("facet_counts")   # only page 1 asks for facets
            page_hits = _raw.get("hits", [])
            if not page_hits:
                break
            all_hits.extend(page_hits)
            if len(all_hits) >= _raw.get("found", 0):
                break

        if ctx_hook and all_hits:
            K = 60
            _scores: dict[str, float] = {}
            _all_docs: dict[str, dict] = {}
            for _rank, _hit in enumerate(all_hits):
                _doc = _hit.get("document", {})
                _did = _doc.get("id", str(_rank))
                _scores[_did] = 1.0 / (K + _rank + 1)
                _all_docs[_did] = _doc
            ctx_hook(_scores, _all_docs)
            _hit_by_id = {_h["document"]["id"]: _h for _h in all_hits if "document" in _h}
            all_hits = [
                _hit_by_id[_d]
                for _d in sorted(_all_docs.keys(), key=lambda d: _scores[d], reverse=True)
                if _d in _hit_by_id
            ]

        total = last_raw.get("found", len(all_hits))
        start = (req.page - 1) * req.per_page
        result: dict = {
            **last_raw,
            "hits":  all_hits[start : start + req.per_page],
            "found": total,
            "page":  req.page,
        }
        # Facets were requested on page 1 only; later pages would overwrite them with none.
        if first_facets is not None:
            result["facet_counts"] = first_facets
        return result

    # ── Standard path — single Typesense call ────────────────────────────────
    # filter_by is handled natively; Typesense paginates on its own.
    if meta.is_external:
        vec = None
        if mode in ("hybrid", "semantic") and not is_browse:
            vec = await embedding_service.embed_query(req.q, model=effective_model)
            if ctx and ctx.vector_seed_ids and vec and get_cc_vector_blending_enabled() and is_browse:
                vec = await fetch_preference_vector(ctx, [meta.external_collection], vec)
        raw = await asyncio.to_thread(ts.search_external,
            meta.external_collection,
            req.q,
            meta.external_filter,
            meta.external_query_by,
            vec,
            req.page,
            req.per_page,
            exclude_vec=exclude_vec,
            post_rrf_hook=ctx_hook,
        )
        raw = wrap_external_results(raw, meta)
    elif mode in ("hybrid", "semantic") and not is_browse:
        vec = await embedding_service.embed_query(req.q, model=effective_model)
        if vec:
            if ctx and ctx.vector_seed_ids and get_cc_vector_blending_enabled() and is_browse:
                vec = await fetch_preference_vector(ctx, [ts.collection_name(meta.id)], vec)
            raw = await asyncio.to_thread(ts.search_with_vec,
                meta.id, req.q, vec, req.page, req.per_page,
                version_boost=meta.version_boost,
                exclude_vec=exclude_vec,
                post_rrf_hook=ctx_hook,
                filter_by=ts_filter,
                pinned_hits=pinned or None,
                query_by=ts_query_by,
                facet_fields=ts_facet_fields or None,
                embed_model=effective_model,
                semantic_only=mode == "semantic",
                group_chunks=chunking.is_applied(meta.chunking),
            )
        else:
            raw = await asyncio.to_thread(ts.search_documents, meta.id, req.q, "lexical", req.page, req.per_page,
                                      exclude_vec=exclude_vec, post_rrf_hook=ctx_hook,
                                      filter_by=ts_filter,
                                      pinned_hits=pinned or None,
                                      query_by=ts_query_by,
                                      facet_fields=ts_facet_fields or None,
                                      group_chunks=chunking.is_applied(meta.chunking))
    else:
        raw = await asyncio.to_thread(ts.search_documents, meta.id, req.q, "lexical", req.page, req.per_page,
                                  exclude_vec=exclude_vec, post_rrf_hook=ctx_hook,
                                  filter_by=ts_filter,
                                  pinned_hits=pinned or None,
                                  query_by=ts_query_by,
                                  facet_fields=ts_facet_fields or None,
                                  group_chunks=chunking.is_applied(meta.chunking))

    return raw
