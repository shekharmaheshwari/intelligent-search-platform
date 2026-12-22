// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { render } from '@testing-library/svelte';
import SearchPage from '../../src/components/renderer/SearchPage.svelte';
import { defaultPageConfig } from '../../src/lib/types';

describe('published page custom CSS', () => {
  it('comes after the theme variables, so it can override them', () => {
    const config = { ...defaultPageConfig(), index_id: 'i1',
      custom_css: { lang: 'css' as const, source: ':root { --accent: #2f6b3a }', compiled: '.isp-page { --accent: #2f6b3a; }', hash: 'h' } };
    const { container } = render(SearchPage, { props: { config } });
    const styles = [...container.querySelectorAll('style')];
    const theme = styles.findIndex(s => s.hasAttribute('data-isp-theme'));
    const page  = styles.findIndex(s => s.getAttribute('data-isp-css') === 'page');
    expect(theme).toBeGreaterThanOrEqual(0);
    expect(page).toBeGreaterThan(theme);
    expect(styles[page].textContent).toContain('--accent: #2f6b3a');
    expect(styles[page].textContent).not.toContain(':root');
    expect(container.querySelector('.page.isp-page')).not.toBeNull();
  });
});
