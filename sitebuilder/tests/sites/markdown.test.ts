// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { renderMarkdown } from '../../src/lib/helpers/markdown';

describe('renderMarkdown', () => {
  it('renders the allowed constructs', () => {
    expect(renderMarkdown('## Visit\nOpen **daily**, *9–6*.\n\n- Ferns\n- Pots\n\n1. One\n2. Two'))
      .toBe('<h2>Visit</h2>\n<p>Open <strong>daily</strong>, <em>9–6</em>.</p>\n<ul><li>Ferns</li><li>Pots</li></ul>\n<ol><li>One</li><li>Two</li></ol>');
    expect(renderMarkdown('See [our shop](/shop) or [map](https://x.example/m?a=1&b=2)'))
      .toBe('<p>See <a href="/shop">our shop</a> or <a href="https://x.example/m?a=1&amp;b=2" rel="noopener noreferrer">map</a></p>');
  });

  it('never renders raw HTML or unsafe links', () => {
    const ALLOWED = new Set(['P', 'A', 'STRONG', 'EM', 'CODE', 'UL', 'OL', 'LI', 'H2', 'H3']);
    const nasty = [
      '<script>alert(1)</script> <img src=x onerror=alert(1)> [x](javascript:alert(1)) [y](" onmouseover=alert(1))',
      '[q](https://x.example/"onclick="a)', '**<b>bold</b>**', '<a href="javascript:x">a</a>', '[a](//evil.example)',
      '## <svg onload=alert(1)>', '- [l](data:text/html,x)',
    ];
    for (const src of nasty) {
      const doc = new DOMParser().parseFromString(`<div>${renderMarkdown(src)}</div>`, 'text/html');
      for (const el of doc.body.firstElementChild!.querySelectorAll('*')) {
        expect(ALLOWED.has(el.tagName), `${el.tagName} from ${src}`).toBe(true);
        for (const attr of el.getAttributeNames()) expect(['href', 'rel'], `${attr} from ${src}`).toContain(attr);
        const href = el.getAttribute('href');
        if (href) expect(href, src).toMatch(/^(https:\/\/|\/(?!\/)|#|mailto:)/);
      }
    }
    expect(renderMarkdown('<script>x</script>')).toContain('&lt;script&gt;');
  });

  it('handles empty and odd input', () => {
    expect(renderMarkdown('')).toBe('');
    expect(renderMarkdown(42)).toBe('');
    expect(renderMarkdown('# Not a heading level we allow')).toBe('<p># Not a heading level we allow</p>');
  });
});
