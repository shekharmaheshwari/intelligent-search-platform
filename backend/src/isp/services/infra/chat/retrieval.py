# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Retrieval — hybrid (lexical + structured + semantic) Typesense search, RRF
merge, and the deterministic sorted-search path for a resolved superlative.

Relevance floors (dropping weak lexical/semantic hits before the RRF merge)
live in search_relevance.py, shared with typesense_client.search_with_vec —
the equivalent merge used by the listing page's search. See that module for
the full rationale and calibration notes.
"""
from __future__ import annotations
from isp.services.domain.reasoning_data import read_reasoning_data, reasoning_context
import asyncio
import json
import logging
from typing import Callable

from isp.config import settings
from isp.services.domain.query_boost import serving as query_boost
from isp.services.infra import typesense_client as ts
from isp.services.infra import embedding_service
from isp.services.infra.embedding_service import embed_query as _embed_query
from isp.services.domain import chunking, index_service, search_relevance

log = logging.getLogger(__name__)

_RRF_N = 15
# Context size: top records, at most _PER_DOC passages from one source document
# so a long page (many matching chunks) can't fill the whole context.
_TOP_N = 5
_PER_DOC = 2


def _top_hits(ranked_docs: list[dict]) -> list[dict]:
    return [{"document": d} for d in chunking.top_per_parent(ranked_docs, _TOP_N, _PER_DOC)]


# Chunked index: each leg returns _RRF_N *documents* with up to _PER_DOC passages
# each, so one long page can't fill the candidate pool. The vector leg groups its
# k nearest chunks, so k is widened to still reach _RRF_N documents.
_GROUPED_K = _RRF_N * 8


async def _index_chat_settings(index_id: str) -> tuple[bool, list[str]]:
    """(is the index chunked, fields marked Chat on its Fields tab)."""
    try:
        meta = await index_service.get_index(index_id)
    except Exception:
        log.warning("chat: could not read index settings for index_id=%s", index_id, exc_info=True)
        return False, []
    if not meta:
        return False, []
    fields = [fc["name"] for fc in meta.field_config or []
              if fc.get("chat") and fc.get("name") and fc["name"] not in _BLOCK_FIELDS]
    return chunking.is_applied(meta.chunking), fields


# Already in every context block, so never repeated as a chat field.
_BLOCK_FIELDS = {"title", "content", "chatContent"}
_CHAT_VALUE_MAX = 300        # one field's value
_CHAT_FIELDS_MAX = 1200      # all Chat fields of one result together


_CHAT_DEPTH_MAX = 3          # nesting levels shown before "…"


def _bounded(value, budget: int, depth: int = 0) -> str:
    """
    Text for a Chat value, built only up to ``budget`` characters: a long list,
    a large dict or one huge nested entry stops as soon as the budget is spent,
    so the cost is bounded by the budget, not the size of the value. Nested
    lists and objects keep their facts ({"sizes": ["S", "M"]} → "sizes: [S, M]")
    down to _CHAT_DEPTH_MAX levels.
    """
    if budget <= 0:
        return "…"
    if isinstance(value, str):
        return value if len(value) <= budget else value[:budget] + "…"
    if isinstance(value, (bool, int, float)) or value is None:
        return str(value)
    if depth >= _CHAT_DEPTH_MAX:
        return "…"
    if isinstance(value, dict):
        items = ((k, v) for k, v in value.items() if v not in (None, "", [], {}))
        render = lambda kv, room: f"{_bounded(kv[0], room)}: {_bounded(kv[1], room - len(str(kv[0])[:room]) - 2, depth + 1)}"
        open_, close = ("{", "}") if depth else ("", "")
    elif isinstance(value, (list, tuple, set)):
        items = (v for v in value if v not in (None, "", [], {}))
        render = lambda v, room: _bounded(v, room, depth + 1)
        open_, close = ("[", "]") if depth else ("", "")
    else:
        return _bounded(str(value)[: budget + 1], budget)
    parts, used = [], 0
    for item in items:
        if used >= budget:
            parts.append("…")
            break
        part = render(item, budget - used)
        parts.append(part)
        used += len(part) + 2
    return open_ + ", ".join(parts) + close


def _chat_value(value) -> str:
    text = _bounded(value, _CHAT_VALUE_MAX).strip()
    return text if len(text) <= _CHAT_VALUE_MAX + 1 else text[:_CHAT_VALUE_MAX] + "…"


def _chat_field_lines(doc: dict, meta: dict, chat_fields: list[str]) -> str:
    """
    The values of the operator's Chat fields, labelled, for the model. Without
    these the model only sees title and content, so an index with no chatContent
    extension could not answer "which perfumes are under $100?" even though
    price is on every card. Fields are added in the operator's order until the
    per-result budget is used, so many or large Chat fields cannot crowd out
    the other results in the prompt.
    """
    lines, used = [], 0
    for name in chat_fields:
        value = doc[name] if name in doc else meta.get(name)
        if value is None or value == "" or value == [] or value == {}:
            continue
        line = f"\n  {name}: {_chat_value(value)}"
        if used + len(line) > _CHAT_FIELDS_MAX:
            break
        lines.append(line); used += len(line)
    return "".join(lines)


def _build_search_params(
    query: str, col: str, vec: list[float] | None,
    query_by: str, query_by_weights: str | None,
    facet_query_by: str | None, price_filter: str | None,
    grouped: bool = False,
) -> list[dict]:
    group = {"group_by": chunking.GROUP_FIELD, "group_limit": _PER_DOC} if grouped else {}
    lex: dict = {
        "collection": col, "q": query, "query_by": query_by,
        "per_page": str(_RRF_N), "exclude_fields": "vec", **group,
    }
    if query_by_weights:
        lex["query_by_weights"] = query_by_weights
    if price_filter:
        lex["filter_by"] = price_filter
    searches = [lex]

    if facet_query_by:
        struct: dict = {
            "collection": col, "q": query, "query_by": facet_query_by,
            "num_typos": "0", "per_page": str(_RRF_N), "exclude_fields": "vec", **group,
        }
        if price_filter:
            struct["filter_by"] = price_filter
        searches.append(struct)

    if vec:
        vec_str = ",".join(str(v) for v in vec)
        sem: dict = {
            "collection": col, "q": "*", "query_by": "title",
            "vector_query": f"vec:([{vec_str}], k:{_GROUPED_K if grouped else _RRF_N})",
            "per_page": str(_RRF_N), "exclude_fields": "vec", **group,
        }
        if price_filter:
            sem["filter_by"] = price_filter
        searches.append(sem)

    return searches


def _rrf_merge(
    results_list: list[dict], has_struct: bool, has_vec: bool, query: str = "",
    embed_model: str | None = None, boost_rules: list[dict] | None = None,
    post_merge_hook: Callable[[dict, dict], None] | None = None,
) -> list[dict]:
    idx = 0
    lex_hits    = results_list[idx].get("hits", []) if idx < len(results_list) else []
    lex_hits    = search_relevance.filter_lexical_hits(lex_hits, query)
    idx += 1
    struct_hits = results_list[idx].get("hits", []) if (has_struct and idx < len(results_list)) else []
    struct_hits = search_relevance.filter_lexical_hits(struct_hits, query)
    if has_struct:
        idx += 1
    sem_hits    = results_list[idx].get("hits", []) if (has_vec and idx < len(results_list)) else []
    sem_hits    = search_relevance.filter_semantic_hits(sem_hits, embed_model)

    if not has_struct and not has_vec:
        if not boost_rules and post_merge_hook is None:
            return _top_hits([h["document"] for h in lex_hits])
        # Same operator-defined boost rules the main search endpoint applies
        # (routers/search.py) — chat runs its own separate RRF merge, so
        # nothing shares that call automatically; this is that same
        # ts.apply_boost_rules(scores, all_docs, rules, query) pattern,
        # applied to this branch's lexical-only candidate set.
        scores = {h["document"]["id"]: (0.2 / (61 + rank) if post_merge_hook else 0.0)
                  for rank, h in enumerate(lex_hits)}
        all_docs = {h["document"]["id"]: h["document"] for h in lex_hits}
        if boost_rules:
            ts.apply_boost_rules(scores, all_docs, boost_rules, query=query)
        if post_merge_hook:
            post_merge_hook(scores, all_docs)
        ranked = sorted(all_docs.keys(), key=lambda d: scores[d], reverse=True)
        return _top_hits([all_docs[did] for did in ranked])

    K = 60
    lex_map    = {h["document"]["id"]: (r, h["document"]) for r, h in enumerate(lex_hits)}
    struct_map = {h["document"]["id"]: (r, h["document"]) for r, h in enumerate(struct_hits)}
    sem_map    = {h["document"]["id"]: (r, h["document"]) for r, h in enumerate(sem_hits)}

    # struct was 0.6 (dominant) on the assumption it always searches short,
    # genuinely categorical facet values (see the commit that introduced it:
    # "plants which are pet safe" resolving off pet_safety_label) — a clean
    # exact-match win worth trusting over lexical/semantic noise. It's since
    # been repurposed to run over chatContent (a long free-text attribute
    # summary, not a facet value), where num_typos=0 against a single common
    # word (e.g. "airpods") ties every containing document at an identical
    # score; Typesense then breaks that tie by document order, not
    # relevance, and 0.6 let that arbitrary order override everything else —
    # e.g. outranking real AirPods products with a charger merely mentioning
    # AirPods compatibility. sem is the most reliable signal for a bare
    # product-name query — a real match sits far closer in embedding space
    # than an incidental mention does (observed: ~0.44-0.49 cosine distance
    # for genuine AirPods vs. ~0.53+ for chargers/kits on this same query) —
    # so it gets the plurality; lex and struct drop to equal, smaller votes.
    # Verified against 7 queries across two indexes
    # (generic product name, category, device+category, and two genuine
    # short-facet attribute queries on Plants) — identical or better results
    # on every one, including both attribute-facet cases the old 0.6 was
    # tuned for.
    scores: dict[str, float] = {}
    for did, (rank, _) in lex_map.items():
        scores[did] = scores.get(did, 0) + 0.2 / (K + rank + 1)
    for did, (rank, _) in struct_map.items():
        scores[did] = scores.get(did, 0) + 0.2 / (K + rank + 1)
    for did, (rank, _) in sem_map.items():
        scores[did] = scores.get(did, 0) + 0.6 / (K + rank + 1)

    all_docs = {**{d: doc for d, (_, doc) in lex_map.items()},
                **{d: doc for d, (_, doc) in struct_map.items()},
                **{d: doc for d, (_, doc) in sem_map.items()}}

    # Operator-defined boost rules (routers/search.py's ts.apply_boost_rules) —
    # applied post-merge, same as the main search endpoint, so a rule built in
    # Settings affects chat results too instead of only the product-grid search.
    if boost_rules:
        ts.apply_boost_rules(scores, all_docs, boost_rules, query=query)

    if post_merge_hook:
        post_merge_hook(scores, all_docs)

    ranked = sorted(all_docs.keys(), key=lambda d: scores[d], reverse=True)
    return _top_hits([all_docs[did] for did in ranked])


def _hit_to_card_and_block(hit: dict, i: int, chat_fields: list[str] = ()) -> tuple[dict, str]:
    doc  = hit.get("document", {})
    meta: dict = {}
    raw = doc.get("metadata", "")
    if raw:
        try:
            meta = json.loads(raw)
        except Exception:
            log.debug("_hit_to_card_and_block: could not parse metadata JSON for doc id=%s",
                     doc.get("id"), exc_info=True)

    title = doc.get("title", "")
    url   = doc.get("url", "")

    raw_price = meta.get("price", meta.get("Price", ""))
    price = str(raw_price) if raw_price != "" else ""

    images_field = meta.get("images")
    if isinstance(images_field, list):
        image = images_field[0] if images_field else ""
    else:
        image = meta.get("image_url", meta.get("image", meta.get("Image", meta.get("thumbnail", ""))))

    # In a chunked index a record's content is bounded by the chunk size (a
    # passage, or a whole short doc) — send it whole; otherwise the curated
    # chatContent, or the start of the document.
    if chunking.from_chunked_index(doc):
        chat_ctx = doc.get("content", "")
    else:
        chat_ctx = doc.get("chatContent") or doc.get("content", "")[:300]
    block = f"{i}. {title}\n  {chat_ctx}" if chat_ctx else f"{i}. {title}"
    block += _chat_field_lines(doc, meta, list(chat_fields))
    reasoning = read_reasoning_data(doc.get("reasoningData", meta.get("reasoningData")))
    block += reasoning_context(reasoning)
    # Fields beyond the original 4 (id/title/price/url/image) exist so the
    # PLP's chat widget can render the same rich product card used on the
    # main grid (swatches, manufacturer, stock badge) instead of a
    # thinner chat-only card — additive, existing consumers reading only
    # the original fields are unaffected.
    card = {
        # The source document's id, not a chunk record id.
        "id": doc.get("parent_id") or doc.get("id", ""), "title": title, "price": price, "url": url, "image": image,
        "bundle_price": doc.get("price"),
        "reasoningData": reasoning,
        "manufacturer": meta.get("manufacturer", ""),
        "category": meta.get("category", ""),
        "color_options": meta.get("color_options") or [],
        "in_stock": meta.get("in_stock", True),
        "is_featured": doc.get("is_featured", False),
        # Consistent, display-safe feature/spec blurb built at indexing time
        # by a card_summary_*.js extension (see docs/ — mirrors chatContent's
        # per-index-type pattern, but excludes fields already on this card
        # and strips HTML). "" when no such extension is assigned to this
        # index, same graceful-absence behavior as every other meta.get here.
        "summary": doc.get("cardSummary", ""),
    }
    return card, block


async def search_context(
    query: str, index_id: str,
    query_by: str = "title,content",
    query_by_weights: str | None = None,
    facet_query_by: str | None = None,
    price_filter: str | None = None,
    boost_rules: list[dict] | None = None,
) -> tuple[list[dict], str]:
    log.debug("chat vector embedding request: query=%r", query)
    vec    = await _embed_query(query)
    log.debug("chat vector embedding response: dim=%s", len(vec) if vec else 0)

    col    = ts.collection_name(index_id)
    client = ts.get_client()
    grouped, chat_fields = await _index_chat_settings(index_id)

    searches = _build_search_params(
        query, col, vec, query_by, query_by_weights, facet_query_by, price_filter,
        grouped=grouped,
    )
    log.debug("chat typesense request: collection=%s searches=%s",
              col, json.dumps([{k: v for k, v in s.items() if k != "vector_query"}
                               for s in searches]))
    resp = await asyncio.to_thread(
        lambda: client.multi_search.perform({"searches": searches}, {})
    )
    log.debug(
        "chat typesense response: hit_counts=%s",
        [len(r.get("hits", [])) for r in resp.get("results", [])],
    )
    post_merge_hook = None
    if settings.chat_query_boost_enabled:
        try:
            async def reuse_vector(_query: str) -> list[float]:
                return vec or []

            boosts = await query_boost.resolve(
                index_id, query,
                embed_model=embedding_service.get_current_model(),
                embed=reuse_vector if vec else None,
            )
            post_merge_hook = query_boost.make_hook(boosts, q=query)
        except Exception:
            log.warning("Chat query boost unavailable; retaining baseline retrieval", exc_info=True)

    hits = _rrf_merge(
        [ts.flatten_groups(r) for r in resp.get("results", [])],
        has_struct=facet_query_by is not None,
        has_vec=vec is not None,
        query=query,
        # _embed_query above was called with no model override, so it always
        # embeds with whatever the global current model is — that's the
        # model these vectors (and thus vector_distance) actually came from.
        embed_model=embedding_service.get_current_model(),
        boost_rules=boost_rules,
        post_merge_hook=post_merge_hook,
    )

    cards, parts = [], []
    for i, hit in enumerate(hits, 1):
        card, block = _hit_to_card_and_block(hit, i, chat_fields)
        parts.append(block)
        # Two passages of one document → two context blocks, one card.
        if all(c["id"] != card["id"] for c in cards):
            cards.append(card)

    return cards, "\n\n".join(parts)


def _ordinal_labels(phrase: str) -> list[str]:
    """
    ("cheapest", "2nd cheapest", "3rd cheapest") for the matched superlative
    phrase — works generically for any matched phrase, including multi-word
    ones ("most expensive" -> "2nd most expensive"), since English forms this
    ordinal the same way regardless of the specific adjective.
    """
    return [phrase, f"2nd {phrase}", f"3rd {phrase}"]


async def search_context_sorted(
    query: str, index_id: str, sort_field: str, sort_direction: str,
    query_by: str = "title,content",
    query_by_weights: str | None = None,
    price_filter: str | None = None,
    superlative_phrase: str | None = None,
) -> tuple[list[dict], str]:
    """
    Deterministic path for a resolved superlative query (see
    docs/superlativePriceDesign.md). A single Typesense search sorted by
    sort_field — RRF blending is skipped entirely, not reweighted, since
    blending in a semantic-similarity signal that has no concept of the
    target field is exactly what causes a superlative query to rank the
    wrong item first. Text narrowing (e.g. "iphone" in "cheapest iphone")
    still applies via query_by; only the ranking is overridden.

    The top 3 hits get an explicit rank label ("(cheapest)", "(2nd cheapest)",
    "(3rd cheapest)") written directly into their context block, not just left
    as positional order — the model only has to copy a label it can already
    see, instead of inferring rank from list position, which is the exact
    inference it's been shown to get wrong even on correctly sorted data.
    """
    col    = ts.collection_name(index_id)
    client = ts.get_client()
    search: dict = {
        "collection": col, "q": query, "query_by": query_by,
        "sort_by": f"{sort_field}:{sort_direction}",
        "per_page": "5", "exclude_fields": "vec",
    }
    if query_by_weights:
        search["query_by_weights"] = query_by_weights
    if price_filter:
        search["filter_by"] = price_filter
    log.debug("chat typesense request (superlative sort): collection=%s search=%s",
              col, json.dumps(search))
    resp = await asyncio.to_thread(
        lambda: client.multi_search.perform({"searches": [search]}, {})
    )
    hits = resp.get("results", [{}])[0].get("hits", [])
    log.debug("chat typesense response (superlative sort): hit_count=%s", len(hits))

    labels = _ordinal_labels(superlative_phrase) if superlative_phrase else []
    _, chat_fields = await _index_chat_settings(index_id)

    cards, parts = [], []
    for i, hit in enumerate(hits, 1):
        card, block = _hit_to_card_and_block(hit, i, chat_fields)
        if i <= len(labels):
            block = block.replace(f"{i}. {card['title']}", f"{i}. {card['title']} ({labels[i - 1]})", 1)
        cards.append(card)
        parts.append(block)

    return cards, "\n\n".join(parts)


_QTY_PAGE_SIZE = 250          # Typesense's per_page maximum
_QTY_MAX_CANDIDATES = 5000


def _price_at_quantity(doc: dict, count_field: str, price_field: str, n: int) -> float | None:
    """Price aligned with quantity n in the doc's parallel arrays, else None."""
    counts, prices = doc.get(count_field), doc.get(price_field)
    if not isinstance(counts, list) or not isinstance(prices, list) or len(counts) != len(prices):
        return None
    for c, p in zip(counts, prices):
        try:
            if int(c) == n and p is not None:
                return float(p)
        except (TypeError, ValueError):
            continue
    return None


async def search_context_at_quantity(
    query: str, index_id: str, count_field: str, price_field: str, n: int,
    sort_direction: str,
    query_by: str = "title,content",
    query_by_weights: str | None = None,
    base_filter: str | None = None,
    superlative_phrase: str | None = None,
    unapplied_terms: list[str] | None = None,
) -> tuple[list[dict], str]:
    """
    Price superlative at a specific quantity ("cheapest plan for 3 lines").
    search_context_sorted sorts by a scalar price, which for quantity-priced
    items is only the lowest starting price — the wrong number to rank by.
    Instead: filter to items offered at n (base_filter already carries
    count_field:=n), read each item's price at n from the aligned
    count/price arrays, and sort on that. Quantity-filtered result sets are
    small, so one page of candidates is fetched and sorted in Python. Items
    whose arrays don't yield a price at n are dropped rather than guessed.

    The candidate set is defined by the hard filters only (q="*"): leftover
    free text is NOT used to narrow. Measured on the plans index, the
    leftover is mostly the catalog's own entity noun ("plan"), which appears
    in only some docs' text — narrowing on it silently drops the true
    cheapest item (Essentials Saver for 1 line, Essentials for 4 lines).
    A superlative over an incomplete candidate set is wrong, not just
    weaker, so completeness wins. Constraints the leftover text names
    ("netflix", "without hulu", "Essentials") arrive as structured clauses
    inside base_filter instead (see query_filters.text_constraint_filters);
    words that resolved to nothing are passed as `unapplied_terms` and stated
    in the context so the model can say they were not applied, rather than
    answering as if they had been. `query` is used for logging only.
    """
    col    = ts.collection_name(index_id)
    client = ts.get_client()
    search: dict = {"collection": col, "q": "*", "query_by": query_by,
                    "per_page": str(_QTY_PAGE_SIZE), "exclude_fields": "vec"}
    if base_filter:
        search["filter_by"] = base_filter
    log.debug("chat typesense request (quantity superlative): collection=%s n=%s text=%r search=%s",
              col, n, query, json.dumps(search))
    # Rank over the COMPLETE filtered set: the true min/max can sit on any
    # page, so page through all of it (capped — a quantity filter normally
    # leaves a small set; hitting the cap is logged, not silently truncated).
    hits: list[dict] = []
    page = 1
    while True:
        page_search = {**search, "page": str(page)}
        resp = await asyncio.to_thread(
            lambda: client.multi_search.perform({"searches": [page_search]}, {})
        )
        result = resp.get("results", [{}])[0]
        if result.get("error") or result.get("message"):
            # multi_search reports per-search failures in-band; an unnoticed
            # one would look exactly like "no matching products".
            log.warning("quantity superlative search failed: index=%s filter=%r error=%s",
                        index_id, search.get("filter_by"), result.get("error") or result.get("message"))
            break
        page_hits = result.get("hits", [])
        hits.extend(page_hits)
        found = int(result.get("found", 0) or 0)
        if len(page_hits) < _QTY_PAGE_SIZE or len(hits) >= found:
            break
        if len(hits) >= _QTY_MAX_CANDIDATES:
            log.warning("quantity superlative candidate cap hit: index=%s n=%s found=%s cap=%s",
                        index_id, n, found, _QTY_MAX_CANDIDATES)
            break
        page += 1
    priced = [(p, h) for h in hits
              if (p := _price_at_quantity(h.get("document", {}), count_field, price_field, n)) is not None]
    priced.sort(key=lambda ph: ph[0], reverse=(sort_direction == "desc"))
    priced = priced[:5]
    log.debug("chat typesense response (quantity superlative): hit_count=%s priced=%s",
              len(hits), [(h["document"].get("title"), p) for p, h in priced])

    labels = _ordinal_labels(superlative_phrase) if superlative_phrase else []
    _, chat_fields = await _index_chat_settings(index_id)
    cards, parts = [], []
    for i, (price, hit) in enumerate(priced, 1):
        card, block = _hit_to_card_and_block(hit, i, chat_fields)
        label = f" ({labels[i - 1]} at quantity {n})" if i <= len(labels) else ""
        block = block.replace(f"{i}. {card['title']}", f"{i}. {card['title']}{label}", 1)
        block += f"\n  Price at quantity {n} ({count_field}={n}): {price:g}"
        cards.append(card)
        parts.append(block)
    if unapplied_terms:
        parts.insert(0, "Note: these requested terms matched no product title or feature "
                        f"and were NOT applied as filters: {', '.join(unapplied_terms)}. "
                        "Say so if they matter to the answer.")
    return cards, "\n\n".join(parts)


def pinned_cards(messages: list[dict]) -> list[dict]:
    """Return product cards from the most recent assistant turn."""
    for m in reversed(messages):
        if m.get("role") == "assistant" and m.get("products"):
            return m["products"]
    return []


def merge_cards(primary: list[dict], pinned: list[dict]) -> list[dict]:
    """Top 3 from rewritten search + up to 2 from prior context, deduplicated."""
    top3 = primary[:3]
    seen = {c["id"] for c in top3}
    extra = [c for c in pinned if c["id"] not in seen]
    return (top3 + extra)[:5]
