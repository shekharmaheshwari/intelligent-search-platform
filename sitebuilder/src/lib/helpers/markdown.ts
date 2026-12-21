// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Small markdown for section text (docs/style.md §6.2): paragraphs, ## / ###
 * headings, - and 1. lists, **bold**, *italic*, `code` and [links](url).
 * Everything is escaped first and only these constructs become tags, so raw
 * HTML in the source is shown as text, never rendered. Links go through
 * safeHref (http(s), site paths, #anchors, mailto:).
 */
import { safeHref } from './linkHelper.js';

const MAX = 20_000;

function escape(s: string): string {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function inline(text: string): string {
  let out = escape(text);
  out = out.replace(/`([^`]+)`/g, '<code>$1</code>');
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  out = out.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>');
  // [label](url): url was escaped above; unescape for the check, then escape again for the attribute.
  out = out.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label: string, url: string) => {
    const raw = url.replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>');
    const href = safeHref(raw);
    if (!href) return label;
    const external = /^https?:\/\//i.test(href);
    return `<a href="${escape(href)}"${external ? ' rel="noopener noreferrer"' : ''}>${label}</a>`;
  });
  return out;
}

/** Markdown → HTML that contains only the tags above. */
export function renderMarkdown(src: unknown): string {
  if (typeof src !== 'string' || !src.trim()) return '';
  const lines = src.slice(0, MAX).replace(/\r\n?/g, '\n').split('\n');
  const html: string[] = [];
  let para: string[] = [];
  let list: { tag: 'ul' | 'ol'; items: string[] } | null = null;

  const flushPara = () => { if (para.length) html.push(`<p>${inline(para.join(' '))}</p>`); para = []; };
  const flushList = () => { if (list) html.push(`<${list.tag}>${list.items.map(i => `<li>${inline(i)}</li>`).join('')}</${list.tag}>`); list = null; };

  for (const line of lines) {
    const t = line.trim();
    let m: RegExpMatchArray | null;
    if (!t) { flushPara(); flushList(); continue; }
    if ((m = t.match(/^(#{2,3})\s+(.+)$/))) {
      flushPara(); flushList();
      const level = m[1].length;
      html.push(`<h${level}>${inline(m[2])}</h${level}>`);
    } else if ((m = t.match(/^[-*]\s+(.+)$/)) || (m = t.match(/^\d+[.)]\s+(.+)$/))) {
      flushPara();
      const tag = /^\d/.test(t) ? 'ol' : 'ul';
      if (!list || list.tag !== tag) { flushList(); list = { tag, items: [] }; }
      list.items.push(m[1]);
    } else {
      flushList();
      para.push(t);
    }
  }
  flushPara(); flushList();
  return html.join('\n');
}
