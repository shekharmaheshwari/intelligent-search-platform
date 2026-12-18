// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import WebsiteConnectorForm from '../../../src/components/sources/WebsiteConnectorForm.svelte';
import {
  initWebsiteForm, validateWebsiteForm, buildWebsiteConfig,
} from '../../../src/components/sources/WebsiteConnectorForm.helpers';

describe('website connector form helpers', () => {
  it('loads a saved follow-links connector and builds the same config back', () => {
    const saved = {
      url: 'https://docs.example.com/guide/', discovery: 'links', max_depth: 2, max_pages: 30,
      content_selector: 'main', user_agent: '', pages_per_worker: 1000, max_workers: 8,
      include_patterns: ['/guide/'], exclude_patterns: ['/tag/'], meta_fields: { 'og:site_name': 'site' },
    };
    const state = initWebsiteForm(saved);
    expect(state.discovery).toBe('links');
    expect(state.maxDepth).toBe(2);
    expect(buildWebsiteConfig(state)).toEqual(saved);
  });

  it('defaults a new form to sitemap and drops blank rows', () => {
    const state = initWebsiteForm({ max_pages: 100 });
    expect(state.discovery).toBe('sitemap');
    expect(state.maxPages).toBe(100);
    state.url = ' https://x.test/sitemap.xml ';
    state.includePatterns = [{ value: ' ' }];
    state.metaFields = [{ key: 'a', value: '' }];
    const cfg = buildWebsiteConfig(state);
    expect(cfg.url).toBe('https://x.test/sitemap.xml');
    expect(cfg.include_patterns).toEqual([]);
    expect(cfg.meta_fields).toEqual({});
    expect(cfg.max_depth).toBeUndefined();
  });

  it('validates the URL for the chosen mode', () => {
    const state = initWebsiteForm({ discovery: 'single' });
    expect(validateWebsiteForm(state)).toBe('Page URL is required');
    state.url = 'https://x.test/a';
    expect(validateWebsiteForm(state)).toBe('');
  });
});

describe('WebsiteConnectorForm', () => {
  it('adds and removes pattern rows', async () => {
    render(WebsiteConnectorForm, { props: { state: initWebsiteForm() } });
    await fireEvent.click(screen.getByText('+ Add include pattern'));
    await fireEvent.click(screen.getByText('+ Add exclude pattern'));
    expect(screen.getAllByLabelText('Include pattern')).toHaveLength(1);
    expect(screen.getAllByLabelText('Exclude pattern')).toHaveLength(1);
    await fireEvent.click(screen.getAllByLabelText('Remove')[0]);
    expect(screen.queryAllByLabelText('Include pattern')).toHaveLength(0);
  });

  it('shows worker settings only when asked', () => {
    const { unmount } = render(WebsiteConnectorForm, { props: { state: initWebsiteForm() } });
    expect(screen.queryByText(/Pages per worker/)).toBeNull();
    unmount();
    render(WebsiteConnectorForm, { props: { state: initWebsiteForm(), showWorkers: true } });
    expect(screen.getByText(/Pages per worker/)).toBeTruthy();
  });
});
