# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Adapters that plug the pipeline domain (``services/domain/pipeline``) into ISP.

Modules:
    schema          Postgres tables (created by ``database.init_db``)
    pg_repository   PipelineRepository on Postgres
    index_searcher  SourceSearcher on ISP indexes (``search_service.run_search``)
    redis_cache     ResultCache on Redis; never raises
    wiring          builds the PipelineService the routers use
"""
