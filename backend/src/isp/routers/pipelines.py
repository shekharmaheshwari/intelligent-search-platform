# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
/v1/pipelines — one search API over several sources (indexes), one tab each.

Thin HTTP layer: request/response schemas are in ``models/pipeline.py``, the
logic in ``services/domain/pipeline`` and the adapters it runs on are wired in
``services/infra/pipeline/wiring.py``. Domain errors map to status codes here.

Auth: admin JWT when ``AUTH_ENABLED=true``, except ``POST /{ref}/search/public``
and ``GET /{ref}/public``, which storefronts call for shoppers.
Pipelines are addressed by id or slug.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Response

from isp.models.pipeline import (
    PipelineIn,
    PipelineOut,
    PipelinePublic,
    PipelineSearchRequest,
    PipelineSearchResponse,
)
from isp.services.domain.pipeline.errors import (
    InvalidPipeline,
    PageTooDeep,
    PipelineNotFound,
    SlugTaken,
    UnknownTab,
)
from isp.services.domain.pipeline.service import PipelineService
from isp.services.infra.pipeline.wiring import get_pipeline_service

router = APIRouter(prefix="/pipelines", tags=["pipelines"])

Service = Depends(get_pipeline_service)


@contextmanager
def _http_errors() -> Iterator[None]:
    try:
        yield
    except PipelineNotFound as e:
        raise HTTPException(404, f"Pipeline '{e}' not found") from e
    except InvalidPipeline as e:
        raise HTTPException(422, {"errors": e.errors}) from e
    except SlugTaken as e:
        raise HTTPException(409, str(e)) from e
    except (UnknownTab, PageTooDeep) as e:
        raise HTTPException(400, str(e)) from e


@router.get("", summary="List pipelines")
async def list_pipelines(svc: PipelineService = Service) -> list[PipelineOut]:
    return [PipelineOut.from_domain(p) for p in await svc.list()]


@router.post("", summary="Create a pipeline", status_code=201)
async def create_pipeline(body: PipelineIn, svc: PipelineService = Service) -> PipelineOut:
    with _http_errors():
        return PipelineOut.from_domain(await svc.create(body.to_domain()))


@router.get("/{ref}", summary="Get a pipeline (admin)")
async def get_pipeline(ref: str, svc: PipelineService = Service) -> PipelineOut:
    with _http_errors():
        return PipelineOut.from_domain(await svc.get(ref))


@router.put("/{ref}", summary="Update a pipeline")
async def update_pipeline(ref: str, body: PipelineIn, svc: PipelineService = Service) -> PipelineOut:
    with _http_errors():
        return PipelineOut.from_domain(await svc.update(ref, body.to_domain()))


@router.delete("/{ref}", summary="Delete a pipeline", status_code=204)
async def delete_pipeline(ref: str, svc: PipelineService = Service) -> Response:
    with _http_errors():
        await svc.delete(ref)
    return Response(status_code=204)


@router.get("/{ref}/public", summary="Tabs of a pipeline (no auth)", tags=["public"])
async def get_public_pipeline(ref: str, svc: PipelineService = Service) -> PipelinePublic:
    with _http_errors():
        return PipelinePublic.from_domain(await svc.get(ref))


@router.post("/{ref}/search/public", summary="Search a pipeline (no auth)", tags=["public"])
async def search_pipeline(ref: str, body: PipelineSearchRequest,
                          svc: PipelineService = Service) -> PipelineSearchResponse:
    """
    Search every enabled source. ``tab`` picks what ``hits`` holds: ``all``
    merges the sources, a source id returns that source's page. ``tabs`` always
    carries every tab's result count, and ``error`` for a source that failed
    or timed out; the other sources still answer.
    """
    with _http_errors():
        result = await svc.search(ref, body.to_domain(), tab=body.tab)
    return PipelineSearchResponse.from_domain(result)
