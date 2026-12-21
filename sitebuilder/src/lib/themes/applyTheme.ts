// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Apply a theme package to a page (docs/style.md §2.4). Pure: returns the new
 * config and a summary, or the reasons it can't be applied. Nothing the user
 * wrote is deleted: matched sections keep their content, unmatched sections with
 * content are kept hidden, and results/filters always stay on a search page.
 */
import type { PageConfig } from '../types.js';
import { withDefaults } from '../types.js';
import { layoutFromLegacy } from '../layout/legacy.js';
import { layoutProblems } from '../layout/validate.js';
import { LAYOUT_RULES, REGION_ORDER, type PageKind, type Region, type Section } from '../layout/schema.js';
import { STORE_KEYS, type ThemePackage } from './package.js';

export interface ApplySummary {
  restyled: string[];      // roles matched: page content kept, theme style applied
  added:    string[];      // roles new from the theme (sample content until edited)
  hidden:   string[];      // page sections the theme has no place for, kept hidden
  removed:  string[];      // empty page sections the theme doesn't use
  layoutChanged: boolean;  // false when the package has no layout for this page kind
}

export type ApplyResult =
  | { ok: true; config: PageConfig; summary: ApplySummary }
  | { ok: false; problems: string[] };

const hasContent = (s: Pick<Section, 'content'>) =>
  Object.values(s.content ?? {}).some(v => (Array.isArray(v) ? v.length > 0 : v !== '' && v != null && v !== false));

function uniqueId(taken: Set<string>, base: string): string {
  let id = base, n = 2;
  while (taken.has(id)) id = `${base}-${n++}`;
  taken.add(id);
  return id;
}

/** Where a kept section can live under the new layout: its region if allowed, else tail, else its first allowed region. */
function keepRegion(s: Section): Region {
  const spec = LAYOUT_RULES.types[s.type];
  const allowed = spec.variant_regions?.[s.style.variant] ?? spec.regions;
  if (s.region && allowed.includes(s.region)) return s.region;
  return allowed.includes('tail') ? 'tail' : allowed[0];
}

export function applyThemePackage(cfgIn: PageConfig, pkg: ThemePackage, kind: PageKind = 'search'): ApplyResult {
  const cfg = withDefaults(cfgIn);
  const look = Object.fromEntries(Object.entries(pkg.theme ?? {}).filter(([k]) => !(STORE_KEYS as readonly string[]).includes(k)));
  const next: PageConfig = {
    ...cfg,
    accent_color: pkg.accent_color || cfg.accent_color,
    theme: { ...cfg.theme, ...look },
    grid: { ...cfg.grid, ...(pkg.grid ?? {}) },
    theme_css: pkg.custom_css?.source?.trim() ? { ...pkg.custom_css } : null,
  };
  const summary: ApplySummary = { restyled: [], added: [], hidden: [], removed: [], layoutChanged: false };
  const themeLayout = pkg.layouts?.[kind];
  if (!themeLayout) return { ok: true, config: next, summary };

  const page = cfg.layout ?? layoutFromLegacy(cfg);
  const byRole = new Map(page.sections.map(s => [s.role, s]));
  const used = new Set<string>();
  const taken = new Set<string>();
  const out: Section[] = [];

  // Singletons (one header, one hero…) match by type when the roles differ.
  const singleton = (t: Section['type']) => LAYOUT_RULES.types[t].max === 1;
  const matchFor = (ts: { role: string; type: Section['type'] }): Section | undefined => {
    const byR = byRole.get(ts.role);
    if (byR && byR.type === ts.type && !used.has(byR.role)) return byR;
    return singleton(ts.type) ? page.sections.find(p => p.type === ts.type && !used.has(p.role)) : undefined;
  };

  for (const ts of themeLayout.sections) {
    const ps = matchFor(ts);
    if (ps) {
      used.add(ps.role);
      out.push({ ...ts, id: uniqueId(taken, ps.id), visible: ps.visible, content: ps.content, placeholder: false });
      summary.restyled.push(ts.role);
    } else {
      const content = ts.content ?? {};
      out.push({ ...ts, id: uniqueId(taken, ts.id || ts.role), visible: ts.visible ?? true, content,
                 placeholder: hasContent({ content }) });
      summary.added.push(ts.role);
    }
  }

  const needFilters = kind === 'search' && (cfg.facets.length > 0 || cfg.features.price_filter);
  const roles = new Set(out.map(s => s.role));
  for (const ps of page.sections) {
    if (used.has(ps.role)) continue;
    const structural = kind === 'search' && (ps.type === 'results' || (ps.type === 'filters' && needFilters));
    if (structural && !out.some(s => s.type === ps.type)) {
      // Default style: results in main; filters as a sidebar, or a top bar if the theme hides the side column.
      const asTopBar = ps.type === 'filters' && themeLayout.aside === 'hidden';
      out.push({ ...ps, id: uniqueId(taken, ps.id), role: roles.has(ps.role) ? `${ps.role}-kept` : ps.role,
                 region: ps.type === 'results' || asTopBar ? 'main' : 'aside',
                 style: { variant: ps.type === 'results' ? 'grid' : asTopBar ? 'top-bar' : 'sidebar', settings: {} } });
      summary.restyled.push(ps.role);
    } else if (hasContent(ps) && !(singleton(ps.type) && out.some(s => s.type === ps.type))) {
      const role = roles.has(ps.role) ? uniqueId(new Set(roles), `${ps.role}-kept`) : ps.role;
      roles.add(role);
      out.push({ ...ps, id: uniqueId(taken, ps.id), role, region: keepRegion(ps), visible: false });
      summary.hidden.push(ps.role);
    } else {
      summary.removed.push(ps.role);
    }
  }

  out.sort((a, b) => REGION_ORDER.indexOf(a.region!) - REGION_ORDER.indexOf(b.region!));
  const layout = { aside: themeLayout.aside, sections: out };
  const problems = layoutProblems(layout.sections, kind);
  if (problems.length) return { ok: false, problems };
  summary.layoutChanged = true;
  return { ok: true, config: { ...next, layout }, summary };
}

/** "2 sections restyled, 1 added, 1 hidden" */
export function describeSummary(s: ApplySummary): string {
  if (!s.layoutChanged) return 'Colours, fonts and CSS only — this theme has no layout for this page.';
  const parts = [
    [s.restyled.length, 'restyled'], [s.added.length, 'added'], [s.hidden.length, 'hidden (kept)'], [s.removed.length, 'removed (empty)'],
  ].filter(([n]) => n) as [number, string][];
  return parts.map(([n, w], i) => `${n}${i === 0 ? ` section${n === 1 ? '' : 's'}` : ''} ${w}`).join(', ') || 'No section changes';
}
