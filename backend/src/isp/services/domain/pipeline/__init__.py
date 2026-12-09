# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Pipelines: one search API over several sources (indexes).

Pure domain package — no database, HTTP or Typesense imports. Infrastructure
plugs in through ``ports``; ``service.PipelineService`` orchestrates.

Modules:
    models      immutable domain types
    ports       interfaces adapters implement (repository, searcher, cache)
    service     orchestration
    fanout      parallel per-source search with limits and timeouts
    merge/      strategies for the merged "All" tab (rrf, interleave)
    filters     shopper filters + per-source fixed filters
    facets      facets shared by every source
    mapping     card field mapping per source
    validation  checks before a pipeline is saved
    errors      domain errors
"""
