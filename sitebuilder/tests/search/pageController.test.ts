// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, afterEach } from 'vitest';
import { get } from 'svelte/store';
import { loadPipelines, onSourceChange } from '../../src/lib/controller/pageController';
import { config, indexFields, ispPipelines, pipelineTabs } from '../../src/lib/stores/builderStore';
import { defaultPageConfig } from '../../src/lib/types';
import { stubFetch, pipelineResponse } from '../helpers';

afterEach(() => { vi.unstubAllGlobals(); config.set(defaultPageConfig()); });

describe('builder: building a page on a pipeline', () => {
  it('sets the pipeline, offers its shared facets and previews its tabs', async () => {
    stubFetch({
      '/v1/pipelines/p1/search/public': () => pipelineResponse({
        facet_counts: [{ field_name: 'brand', counts: [] }, { field_name: 'in_stock', counts: [] }],
      }),
      '/v1/pipelines/p1/public': () => ({ tabs: [{ key: 'all', label: 'All' }, { key: 'phones', label: 'Phones' }] }),
    });
    config.set({ ...defaultPageConfig(), index_id: 'old' });
    await onSourceChange({ kind: 'pipeline', id: 'p1' });
    const cfg = get(config);
    expect([cfg.index_id, cfg.pipeline_id]).toEqual(['', 'p1']);
    expect(cfg.facets).toEqual(['brand', 'in_stock']);
    expect(get(indexFields).map(f => f.name)).toEqual(['brand', 'in_stock']);
    expect(get(pipelineTabs)).toEqual(['All', 'Phones']);
  });

  it('switching back to an index clears the pipeline and its tabs', async () => {
    stubFetch({ '/v1/indexes/i1': () => ({ field_config: [{ name: 'brand', type: 'string', searchable: false, facet: true }] }) });
    config.set({ ...defaultPageConfig(), pipeline_id: 'p1' });
    pipelineTabs.set(['All']);
    await onSourceChange({ kind: 'index', id: 'i1' });
    expect([get(config).index_id, get(config).pipeline_id]).toEqual(['i1', '']);
    expect(get(pipelineTabs)).toEqual([]);
  });

  it('an ISP without pipelines just offers none', async () => {
    stubFetch({});
    await loadPipelines();
    expect(get(ispPipelines)).toEqual([]);
  });
});
