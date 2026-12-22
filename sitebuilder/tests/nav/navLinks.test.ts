// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, beforeEach } from 'vitest';
import { get } from 'svelte/store';
import { render, fireEvent } from '@testing-library/svelte';
import { config } from '../../src/lib/stores/builderStore';
import { defaultPageConfig } from '../../src/lib/types';
import { addLink, moveLink, removeLink, updateLink, visibleLinks, MAX_NAV_LINKS } from '../../src/lib/nav/navLinks';
import NavLinks from '../../src/components/renderer/NavLinks.svelte';
import NavLinksSettings from '../../src/components/builder/NavLinksSettings.svelte';

const L = (label: string, url = '/') => ({ label, url });

describe('header links', () => {
  beforeEach(() => config.set(defaultPageConfig()));

  it('adds, edits, moves and removes links, up to the limit', () => {
    let links = addLink([]);
    links = updateLink(links, 0, { label: 'Shop', url: '/shop' });
    links = [...links, L('Home', '/')];
    links = moveLink(links, 1, -1);
    expect(links.map(l => l.label)).toEqual(['Home', 'Shop']);
    expect(moveLink(links, 0, -1)).toBe(links);
    expect(removeLink(links, 0)).toEqual([L('Shop', '/shop')]);
    const full = Array.from({ length: MAX_NAV_LINKS }, (_, i) => L(`L${i}`));
    expect(addLink(full)).toBe(full);
  });

  it('drops empty labels and unsafe links when shown', () => {
    expect(visibleLinks([L('Home', '/'), L('  '), L('Bad', 'javascript:alert(1)')]))
      .toEqual([{ label: 'Home', href: '/' }, { label: 'Bad', href: '' }]);
  });

  it('renders links in order, and unsafe ones as plain text', () => {
    const { container } = render(NavLinks, { links: [L('Home', '/'), L('Shop', 'https://x.test/shop'), L('Bad', 'javascript:x')] });
    const items = [...container.querySelectorAll('.isp-nav-link')];
    expect(items.map(e => e.textContent)).toEqual(['Home', 'Shop', 'Bad']);
    expect(items.map(e => e.tagName)).toEqual(['A', 'A', 'SPAN']);
    expect(items[1].getAttribute('rel')).toBe('noopener');
  });

  it('is edited from the header settings', async () => {
    const { getByText, getByLabelText } = render(NavLinksSettings);
    await fireEvent.click(getByText('+ Add link'));
    await fireEvent.input(getByLabelText('Link 1 label'), { target: { value: 'Events' } });
    await fireEvent.input(getByLabelText('Link 1 address'), { target: { value: '/events' } });
    expect(get(config).nav_links).toEqual([L('Events', '/events')]);
    await fireEvent.click(getByLabelText('Remove Events'));
    expect(get(config).nav_links).toEqual([]);
  });
});
