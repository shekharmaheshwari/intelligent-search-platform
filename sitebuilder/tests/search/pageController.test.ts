// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, afterEach } from 'vitest';
import { get } from 'svelte/store';
import { editTab, loadPipelines, onSourceChange } from '../../src/lib/controller/pageController';
import {
  config, editingTab, indexFields, ispPipelines, patchTabChat, pipelineTabs, tabFacetOptions, toggleTabFacet,
} from '../../src/lib/stores/builderStore';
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
    const pdp = { enabled: true, fields: [], rows: [], breadcrumb: false, sticky_cart: false, header: true, footer: true };
    config.set({ ...defaultPageConfig(), index_id: 'old', pdp });
    await onSourceChange({ kind: 'pipeline', id: 'p1' });
    const cfg = get(config);
    expect([cfg.index_id, cfg.pipeline_id]).toEqual(['', 'p1']);
    expect(cfg.pdp).toBeUndefined();           // the old index's product page; a pipeline page sets one per tab
    expect(cfg.facets).toEqual(['brand', 'in_stock']);
    expect(get(indexFields).map(f => f.name)).toEqual(['brand', 'in_stock']);
    expect(get(pipelineTabs)).toEqual([{ key: 'all', label: 'All' }, { key: 'phones', label: 'Phones' }]);
    expect(get(editingTab)).toBe('all');
  });

  it("configures a tab: its index's facets are offered, and facets and chat are saved per tab", async () => {
    const { calls } = stubFetch({
      '/v1/indexes/phones': () => ({ field_config: [
        { name: 'brand', type: 'string', searchable: false, facet: true },
        { name: 'storage', type: 'string', searchable: false, facet: true },
        { name: 'title', type: 'string', searchable: true, facet: false },
      ] }),
    });
    config.set({ ...defaultPageConfig(), pipeline_id: 'p1' });
    await editTab('phones');
    expect(get(editingTab)).toBe('phones');
    expect(get(tabFacetOptions).phones).toEqual(['brand', 'storage']);
    await editTab('all');
    await editTab('phones');                                    // loaded once
    expect(calls.filter(c => c.path === '/v1/indexes/phones')).toHaveLength(1);

    toggleTabFacet('phones', 'brand', ['brand', 'storage']);   // starts from "all of them"
    patchTabChat('phones', { enabled: true });
    patchTabChat('phones', { title: 'Phone help' });
    expect(get(config).tabs.phones).toEqual({ facets: ['storage'], chat: { enabled: true, title: 'Phone help' } });
    toggleTabFacet('phones', 'brand', ['brand', 'storage']);
    expect(get(config).tabs.phones.facets).toEqual(['storage', 'brand']);
  });

  it('switching back to an index clears the pipeline and its tabs', async () => {
    stubFetch({ '/v1/indexes/i1': () => ({ field_config: [{ name: 'brand', type: 'string', searchable: false, facet: true }] }) });
    config.set({ ...defaultPageConfig(), pipeline_id: 'p1', tabs: { acc: { facets: ['colour'] } } });
    pipelineTabs.set([{ key: 'all', label: 'All' }]);
    editingTab.set('acc');
    await onSourceChange({ kind: 'index', id: 'i1' });
    expect([get(config).index_id, get(config).pipeline_id]).toEqual(['i1', '']);
    expect(get(pipelineTabs)).toEqual([]);
    expect(get(config).tabs).toEqual({});                       // they belonged to the pipeline
    expect(get(editingTab)).toBe('all');
  });

  it('an ISP without pipelines just offers none', async () => {
    stubFetch({});
    await loadPipelines();
    expect(get(ispPipelines)).toEqual([]);
  });
});
