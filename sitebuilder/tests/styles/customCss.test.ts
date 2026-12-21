// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { customCssTag } from '../../src/lib/styles/customCss';

const css = (compiled: string) => ({ lang: 'css' as const, source: 'ignored', compiled, hash: 'h' });

describe('customCssTag', () => {
  it('is empty without compiled CSS', () => {
    expect(customCssTag(null, 'isp-page', 'page')).toBe('');
    expect(customCssTag(css('  '), 'isp-page', 'page')).toBe('');
  });

  it('wraps compiled CSS in its layer and never renders source', () => {
    const tag = customCssTag(css('.isp-page .x { color: red; }'), 'isp-site', 'site');
    expect(tag).toBe('<style data-isp-css="site">@layer isp-site {\n.isp-page .x { color: red; }\n}</style>');
    expect(tag).not.toContain('ignored');
  });

  it('escapes < so the element cannot be closed early', () => {
    const tag = customCssTag(css('.x { content: "</style><script>" }'), 'isp-page', 'page');
    expect(tag.match(/<\/style>/g)).toHaveLength(1);
    expect(tag).toContain('\\3c /style>');
  });
});
