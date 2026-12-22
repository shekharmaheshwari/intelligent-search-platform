// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { customCssTag } from '../../src/lib/styles/customCss';

const css = (compiled: string) => ({ lang: 'css' as const, source: 'ignored', compiled, hash: 'h' });

describe('customCssTag', () => {
  it('is empty without compiled CSS', () => {
    expect(customCssTag(null)).toBe('');
    expect(customCssTag(css('  '))).toBe('');
  });

  it('holds compiled CSS and never renders source', () => {
    const tag = customCssTag(css('.isp-page .x { color: red; }'));
    expect(tag).toBe('<style data-isp-css="page">\n.isp-page .x { color: red; }\n</style>');
    expect(tag).not.toContain('ignored');
  });

  it('escapes < so the element cannot be closed early', () => {
    const tag = customCssTag(css('.x { content: "</style><script>" }'));
    expect(tag.match(/<\/style>/g)).toHaveLength(1);
    expect(tag).toContain('\\3c /style>');
  });
});
