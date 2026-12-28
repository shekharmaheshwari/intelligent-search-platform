# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""
Image search across a pipeline's sources (public, rate limited per IP).

The image is embedded once; each source then searches its product images
with that vector. Sources without indexed images are skipped, and the All tab
merges hits by similarity.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from isp.models.pipeline import PipelineSearchResponse
from isp.models.pipeline_image import PipelineImageAvailability, PipelineImageSearchRequest
from isp.routers.pipelines import Service, _http_errors
from isp.routers.search import _decode_image, _rate_limited
from isp.services.domain import index_service
from isp.services.domain.pipeline.models import SourceQuery
from isp.services.domain.pipeline.service import PipelineService
from isp.services.infra import image_embedding
from isp.services.infra.image_search_support import image_search_ready

router = APIRouter(prefix="/pipelines", tags=["public"])


@router.post("/{ref}/search/image/public", summary="Search a pipeline by image (no auth)")
async def search_pipeline_by_image(ref: str, body: PipelineImageSearchRequest, request: Request,
                                   svc: PipelineService = Service) -> PipelineSearchResponse:
    """
    Products that look like the photo, from every source with indexed images.
    Send a base64 image, optional text, or both. Customer images are embedded
    and discarded, never stored.
    """
    if await _rate_limited(request):
        raise HTTPException(429, "Too many image searches — try again in a minute")
    model = image_embedding.get_image_model()
    if not model or not image_embedding.model_available(model):
        raise HTTPException(503, "Image search is not configured")
    image_bytes = _decode_image(body.image)
    if image_bytes is None and not body.q.strip():
        raise HTTPException(400, "Provide an image, text, or both")
    with _http_errors():
        await svc.get(ref)   # 404 before paying for an embedding
    try:
        vec = await image_embedding.embed_query(image_bytes, body.q, model)
    except image_embedding.ImageError as exc:
        raise HTTPException(400, str(exc))

    query = SourceQuery(q=body.q, page=body.page, per_page=body.per_page,
                        filters=body.filters, image_vector=tuple(vec))
    with _http_errors():
        result = await svc.search(ref, query, tab=body.tab)
    return PipelineSearchResponse.from_domain(result)


@router.get("/{ref}/search/image/public", summary="Can this pipeline search by image (no auth)")
async def pipeline_image_search_available(ref: str, svc: PipelineService = Service) -> PipelineImageAvailability:
    """``enabled`` when at least one enabled source has product images indexed
    with the current image model; a storefront shows its photo button then."""
    with _http_errors():
        p = await svc.get(ref)
    ready = []
    for s in p.enabled_sources():
        meta = await index_service.get_index(s.index_id)
        if meta and image_search_ready(meta):
            ready.append(s.index_id)
    return PipelineImageAvailability(enabled=bool(ready), sources=ready)
