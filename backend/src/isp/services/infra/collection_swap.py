# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Rebuild into a replacement collection, then switch search to it in one step.

    staging = begin(idx_id, vec_dim)       # isp_{id}__v{n}, empty, settings copied
    ... write documents with collection_name(staging) == "isp_" + staging ...
    switch(idx_id, staging)                # alias isp_{id} → isp_{id}__v{n}

Until :func:`switch`, searches keep reading the old documents; if the rebuild
fails, :func:`discard` removes the half-built collection and nothing changed.

``isp_{id}`` is an alias afterwards. Typesense resolves aliases for documents,
search, schema updates and synonym-set links, so every other caller keeps using
``collection_name(idx_id)``. Later rebuilds swap the alias in one call (no
gap). The first switch of an index built before aliases has to delete the
physical ``isp_{id}`` before the alias can take its name (Typesense refuses an
alias named like an existing collection), so searches can miss for the few
milliseconds between the two calls — once per index. If the alias still can't
be created, a physical ``isp_{id}`` is rebuilt from the finished replacement,
so the index is never left without a collection.

Every Typesense lookup here raises when it can't get an answer: deciding what
to delete from a failed lookup ("no alias") once deleted a live collection.

The previous collection is deleted after the switch, or kept for
:func:`rollback` when ``ISP_KEEP_PREVIOUS_COLLECTION=1`` (one previous version
at most, so storage never grows beyond 2× an index).
"""
from __future__ import annotations

import logging
import os
import time

from isp.services.infra import typesense_client as ts

log = logging.getLogger(__name__)

KEEP_PREVIOUS_ENV = "ISP_KEEP_PREVIOUS_COLLECTION"


def keep_previous() -> bool:
    return os.getenv(KEEP_PREVIOUS_ENV, "").strip().lower() in ("1", "true", "yes")


def _version(idx_id: str, name: str) -> int:
    tail = name[len(ts.collection_name(idx_id) + ts.VERSION_SEP):]
    return int(tail) if tail.isdigit() else 0


def physical_name(staging_id: str) -> str:
    """Typesense collection a staging id writes to."""
    return ts.collection_name(staging_id)


def begin(idx_id: str, vec_dim: int | None) -> str:
    """
    Create an empty replacement collection and return its id (pass it wherever
    an index id is expected: ``ts.import_documents(staging, …)``).

    Leftovers of an earlier failed rebuild (versions newer than the live one)
    are removed first — but only while the index has a live collection. With
    neither an alias nor a physical ``isp_{id}``, a versioned collection may be
    the only copy left (a failed first switch), so nothing is removed.
    """
    live = ts.alias_target(idx_id)
    versions = ts.versioned_collections(idx_id)
    has_live = live is not None or ts.has_physical(ts.collection_name(idx_id))
    live_v = _version(idx_id, live) if live else 0
    for name in versions if has_live else []:
        if _version(idx_id, name) > live_v:
            log.warning("Removing unfinished rebuild collection %s", name)
            ts.delete_physical(name)
    if versions and not has_live:
        log.warning("Index %s has no live collection; keeping %s", idx_id, versions)
    n = max([_version(idx_id, v) for v in ts.versioned_collections(idx_id)] + [0]) + 1
    staging = f"{idx_id}{ts.VERSION_SEP}{n}"
    ts.create_collection(staging, vec_dim=vec_dim)
    copy_settings(idx_id, staging)
    return staging


def copy_settings(idx_id: str, staging: str) -> None:
    """Link the live collection's synonym sets to the replacement (field settings are re-applied after the switch)."""
    client = ts.get_client()
    try:
        linked = client.collections[ts.collection_name(idx_id)].retrieve().get("synonym_sets") or []
    except Exception:
        return                                     # no live collection yet
    wanted = list(dict.fromkeys([*linked, ts.synonym_set_name(idx_id)]))
    existing = []
    for name in wanted:
        try:
            client.synonym_sets[name].retrieve()
            existing.append(name)
        except Exception:
            pass
    if existing:
        client.collections[physical_name(staging)].update({"synonym_sets": existing})


ALIAS_ATTEMPTS = 3


def _point_alias_retrying(idx_id: str, physical: str) -> None:
    for attempt in range(ALIAS_ATTEMPTS):
        try:
            ts.point_alias(idx_id, physical)
            return
        except Exception:
            if attempt == ALIAS_ATTEMPTS - 1:
                raise
            log.warning("Alias update failed for index %s, retrying", idx_id, exc_info=True)
            time.sleep(0.5 * (attempt + 1))


def _migrate_to_alias(idx_id: str, staging: str) -> None:
    """
    First switch of an index built before aliases: its physical ``isp_{id}``
    must go before the alias can take that name. If the alias can't be created,
    ``isp_{id}`` is rebuilt as a physical copy of the finished replacement.
    """
    alias = ts.collection_name(idx_id)
    if keep_previous():
        log.info("Physical collection %s is replaced by an alias; not kept for rollback", alias)
    ts.delete_physical(alias)
    try:
        _point_alias_retrying(idx_id, physical_name(staging))
    except Exception:
        log.error("Could not create alias %s; restoring it as a physical copy of %s",
                  alias, physical_name(staging), exc_info=True)
        try:
            copied = ts.copy_collection(physical_name(staging), alias)
        except Exception as exc:
            # Never leave a partial copy serving, and never lose the complete
            # rebuild: it stays as the only copy (begin() won't clean it up).
            ts.delete_physical(alias)
            raise RuntimeError(
                f"Search for this index is unavailable: the alias {alias} could not be created and "
                f"copying the rebuilt collection failed ({exc}). The complete rebuild is kept as "
                f"{physical_name(staging)}; rebuild again, or point the alias at it.") from exc
        ts.delete_physical(physical_name(staging))
        log.error("Index %s is served by a physical copy (%d documents); the next rebuild retries the alias",
                  idx_id, copied)


def switch(idx_id: str, staging: str) -> str | None:
    """
    Point search at ``staging``. Returns the collection kept for rollback, if any.
    """
    alias = ts.collection_name(idx_id)
    previous = ts.alias_target(idx_id)
    if ts.has_physical(alias):                     # first switch of an index built before aliases
        _migrate_to_alias(idx_id, staging)
    else:
        _point_alias_retrying(idx_id, physical_name(staging))
    kept: str | None = None
    if previous and previous != physical_name(staging):
        if keep_previous():
            kept = previous
        else:
            ts.delete_physical(previous)
    for name in ts.versioned_collections(idx_id):  # at most one previous version survives
        if name not in (physical_name(staging), kept):
            ts.delete_physical(name)
    log.info("Index %s now served by %s (previous kept: %s)", idx_id, physical_name(staging), kept)
    return kept


def discard(staging: str) -> None:
    """Remove a replacement collection that never went live."""
    ts.delete_physical(physical_name(staging))


def previous_version(idx_id: str) -> str | None:
    """The collection kept by the last switch, or None."""
    live = ts.alias_target(idx_id)
    older = [n for n in ts.versioned_collections(idx_id) if n != live]
    return older[-1] if older else None


def rollback(idx_id: str) -> str:
    """
    Serve the collection kept by the last rebuild again; the newer one is deleted.

    Raises:
        LookupError: No previous collection was kept.
    """
    prev = previous_version(idx_id)
    if not prev:
        raise LookupError("No previous collection is kept for this index "
                          f"(set {KEEP_PREVIOUS_ENV}=1 to keep one after each rebuild).")
    live = ts.alias_target(idx_id)
    ts.point_alias(idx_id, prev)
    if live:
        ts.delete_physical(live)
    return prev
