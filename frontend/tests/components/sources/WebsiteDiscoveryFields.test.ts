// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import WebsiteDiscoveryFields from '../../../src/components/sources/WebsiteDiscoveryFields.svelte';
import {
  initDiscovery, discoveryConfig, validateDiscoveryUrl, discoveryOption,
} from '../../../src/components/sources/WebsiteDiscoveryFields.helpers';

describe('website discovery helpers', () => {
  it('treats connectors without a discovery setting as sitemap', () => {
    expect(initDiscovery({ url: 'https://x.test/sitemap.xml' })).toEqual({ discovery: 'sitemap', maxDepth: 5 });
    expect(initDiscovery({ discovery: 'links', max_depth: 2 })).toEqual({ discovery: 'links', maxDepth: 2 });
    expect(initDiscovery({ discovery: 'bogus' }).discovery).toBe('sitemap');
  });

  it('sends link depth only when following links', () => {
    expect(discoveryConfig('links', 3)).toEqual({ discovery: 'links', max_depth: 3 });
    expect(discoveryConfig('single', 3)).toEqual({ discovery: 'single' });
    expect(discoveryConfig('sitemap', 3)).toEqual({ discovery: 'sitemap' });
  });

  it('validates the URL with a label that matches the mode', () => {
    expect(validateDiscoveryUrl('links', ' ')).toBe('Start URL is required');
    expect(validateDiscoveryUrl('single', '')).toBe('Page URL is required');
    expect(validateDiscoveryUrl('sitemap', 'example.com')).toMatch(/full URL/);
    expect(validateDiscoveryUrl('links', 'https://example.com/docs/')).toBe('');
  });
});

describe('WebsiteDiscoveryFields', () => {
  it('switches the URL label and shows link depth only for "follow links"', async () => {
    render(WebsiteDiscoveryFields, { discovery: 'sitemap', url: '' });
    expect(screen.getByText('Sitemap URL')).toBeTruthy();
    expect(screen.queryByText(/Link depth/)).toBeNull();

    await fireEvent.click(screen.getByLabelText('Website (follow links)'));
    expect(screen.getByText('Start URL')).toBeTruthy();
    expect(screen.getByText(/Link depth/)).toBeTruthy();
    expect(screen.getByPlaceholderText(discoveryOption('links').placeholder)).toBeTruthy();

    await fireEvent.click(screen.getByLabelText('Single page'));
    expect(screen.getByText('Page URL')).toBeTruthy();
    expect(screen.queryByText(/Link depth/)).toBeNull();
  });
});

describe('websiteBadge', () => {
  it('labels website connectors by how they find pages', async () => {
    const { websiteBadge } = await import('../../../src/components/sources/WebsiteDiscoveryFields.helpers');
    expect(websiteBadge({ type: 'sitemap' })).toBe('sitemap');
    expect(websiteBadge({ type: 'sitemap', discovery: 'links' })).toBe('website');
    expect(websiteBadge({ type: 'sitemap', discovery: 'single' })).toBe('page');
  });
});
