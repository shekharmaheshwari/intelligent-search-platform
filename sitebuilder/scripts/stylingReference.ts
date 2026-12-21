// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Generates frontend/public/docs/styling.html from the public styling API
 * (src/lib/styles/stylingApi.ts) and the section rules (rules.json).
 *   npm run docs:styling   (scripts/writeStylingReference.ts)
 * A unit test fails when the committed page is out of date.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import { CONTENT_CLASSES, PUBLIC_CLASSES, PUBLIC_VARIABLES, type PublicClass } from '../src/lib/styles/stylingApi';
import { LAYOUT_RULES } from '../src/lib/layout/schema';
import { LAYERS } from '../src/lib/styles/cssLayers.mjs';

const here = dirname(fileURLToPath(import.meta.url));
export const DOCS_DIR = resolve(here, '../../frontend/public/docs');
export const OUT = resolve(DOCS_DIR, 'styling.html');

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const rows = (list: PublicClass[], prefix = '.') =>
  list.map(c => `          <tr><td><code>${prefix}${esc(c.name)}</code></td><td>${esc(c.description)}</td></tr>`).join('\n');

/** The page; `shell` is the head and theme-toggle script of the other docs pages. */
export function renderStylingReference(shell: { head: string; script: string }): string {
  const types = Object.entries(LAYOUT_RULES.types).map(([t, s]) =>
    `          <tr><td><code>${t}</code></td><td>${s.regions.join(', ')}</td><td>${s.variants.map(v => `<code>${v}</code>`).join(' ')}</td></tr>`).join('\n');
  return `${shell.head.replace(/<title>.*<\/title>/, '<title>Styling reference — ISP Docs</title>')}
<body>
  <header>
    <span class="logo-icon">⬡</span>
    <span class="logo-name">Intelligent Search Platform</span>
    <div class="breadcrumb">
      <a href="index.html">Docs</a>
      <span>/</span>
      <span style="color:#aaa">Styling reference</span>
    </div>
    <button id="theme-toggle" class="theme-btn" title="Toggle theme">☀</button>
  </header>

  <div class="layout">
    <nav class="sidebar">
      <ul>
        <li><a href="index.html">← All docs</a></li>
        <li><a href="#rules">How custom CSS applies</a></li>
        <li><a href="#classes">Classes</a></li>
        <li><a href="#content">Content sections</a></li>
        <li><a href="#variables">Variables</a></li>
        <li><a href="#sections">Section types</a></li>
      </ul>
    </nav>
    <div class="content">
      <a class="back-link" href="siteBuilder.html">← Site Builder</a>
      <h1>Styling reference</h1>
      <p class="page-subtitle">Class names and CSS variables that theme, site and page CSS can rely on. Generated from the Site Builder source; renaming or removing one is a breaking change.</p>

      <h2 id="rules">How custom CSS applies</h2>
      <p>Published pages put their styles in cascade layers, lowest first:</p>
      <pre>@layer ${LAYERS.join(', ')};</pre>
      <ul>
        <li><strong>Theme CSS</strong> (from a theme package) is in <code>isp-theme</code>, <strong>site CSS</strong> in <code>isp-site</code>, <strong>page CSS</strong> in <code>isp-page</code>. A later layer wins, whatever the selector.</li>
        <li>The backend compiles CSS or SCSS when you save. Every rule is scoped to <code>.isp-page</code>, and <code>@keyframes</code> and other names get the prefix <code>isp-&lt;owner&gt;-</code>.</li>
        <li>Allowed at-rules: <code>@media</code>, <code>@supports</code>, <code>@container</code>, <code>@keyframes</code>, <code>@font-face</code>, <code>@layer</code> (so no <code>@import</code>). <code>url()</code> may point only to an uploaded ISP asset (<code>/v1/assets/…</code>) or a small <code>data:</code> image; <code>expression()</code> and <code>env()</code> are refused. Up to 50&nbsp;KB of source. The editor lists every problem with its line.</li>
        <li>Set variables on <code>.isp-page</code>: <code>.isp-page { --accent: #2f6b3a; }</code>.</li>
        <li>Every section is wrapped in <code>.isp-section</code> with <code>data-type</code>, <code>data-role</code>, <code>data-variant</code> and <code>data-section</code> (its id), e.g. <code>.isp-section[data-role="hero"]</code>.</li>
      </ul>

      <h2 id="classes">Classes</h2>
      <table>
        <thead><tr><th>Class</th><th>What it is</th></tr></thead>
        <tbody>
${rows(PUBLIC_CLASSES)}
        </tbody>
      </table>

      <h2 id="content">Content sections</h2>
      <p>Each content section also has a modifier class for its variant, <code>.isp-&lt;type&gt;--&lt;variant&gt;</code>.</p>
      <table>
        <thead><tr><th>Class</th><th>What it is</th></tr></thead>
        <tbody>
${rows(CONTENT_CLASSES)}
        </tbody>
      </table>

      <h2 id="variables">Variables</h2>
      <table>
        <thead><tr><th>Variable</th><th>What it sets</th></tr></thead>
        <tbody>
${rows(PUBLIC_VARIABLES, '')}
        </tbody>
      </table>

      <h2 id="sections">Section types</h2>
      <p>Where each section type can go, and its variants. Regions: ${LAYOUT_RULES.regions.map(r => `<code>${r}</code>`).join(', ')}.</p>
      <table>
        <thead><tr><th>Type</th><th>Regions</th><th>Variants</th></tr></thead>
        <tbody>
${types}
        </tbody>
      </table>
    </div>
  </div>
${shell.script}
</body>
</html>
`;
}

/** Head and theme script taken from siteBuilder.html, so every docs page looks the same. */
export function docsShell(): { head: string; script: string } {
  const page = readFileSync(resolve(DOCS_DIR, 'siteBuilder.html'), 'utf8');
  const head = page.slice(0, page.indexOf('</head>') + '</head>'.length);
  const start = page.lastIndexOf('  <script>');
  const script = page.slice(start, page.indexOf('</script>', start) + '</script>'.length);
  return { head, script };
}

