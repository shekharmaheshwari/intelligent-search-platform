// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { req } from '../../lib/http';
import type {
  PipelineBody, PipelineRecord, PipelineSearchRequest, PipelineSearchResponse,
} from './types';

const enc = encodeURIComponent;

/** HTTP calls for pipelines, one method per endpoint. No state, no logic. */
export class PipelineRepository {
  list(): Promise<PipelineRecord[]> {
    return req('/pipelines');
  }

  get(ref: string): Promise<PipelineRecord> {
    return req(`/pipelines/${enc(ref)}`);
  }

  create(body: PipelineBody): Promise<PipelineRecord> {
    return req('/pipelines', { method: 'POST', body: JSON.stringify(body) });
  }

  update(ref: string, body: PipelineBody): Promise<PipelineRecord> {
    return req(`/pipelines/${enc(ref)}`, { method: 'PUT', body: JSON.stringify(body) });
  }

  remove(ref: string): Promise<void> {
    return req(`/pipelines/${enc(ref)}`, { method: 'DELETE' });
  }

  search(ref: string, body: PipelineSearchRequest): Promise<PipelineSearchResponse> {
    return req(`/pipelines/${enc(ref)}/search/public`, { method: 'POST', body: JSON.stringify(body) });
  }

  /** One document from a source, for the card preview. */
  async sampleDocument(indexId: string): Promise<Record<string, unknown> | null> {
    const res = await req<{ hits?: Array<{ document: Record<string, unknown> }> }>(
      `/indexes/${enc(indexId)}/search/public`,
      { method: 'POST', body: JSON.stringify({ q: '*', per_page: 1, mode: 'lexical' }) },
    );
    return res.hits?.[0]?.document ?? null;
  }

  /** Fields a source can filter on (facet fields). External sources have none. */
  async filterableFields(indexId: string): Promise<string[]> {
    try {
      const res = await req<{ fields: Array<{ name: string }> }>(`/indexes/${enc(indexId)}/fields/public`);
      return res.fields.map(f => f.name).filter(n => n !== 'source_type');
    } catch {
      return [];
    }
  }
}

export const pipelineRepository = new PipelineRepository();
