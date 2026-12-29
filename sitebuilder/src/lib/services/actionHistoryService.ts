// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import type { CustomerAction, AffinityDimension, AffinityDimensionsBySource } from '../types.js';
import { isPreviewMode } from '../preview/previewMode.js';

const STORAGE_KEY = 'isp_action_history';
const MAX_HISTORY = 50;
const TTL_MS      = 30 * 24 * 60 * 60 * 1000;

/**
 * Each source index's affinity dimensions (from ISP index config), by index id.
 * ISP builds its browse personalisation by reading `action[dim.action_key ?? dim.field]`,
 * so view events must be keyed by these exact field names to have any effect.
 * A view uses the dimensions of the item's own source, so two sources with the
 * same key but different settings (e.g. price_tier thresholds) each stay right.
 * `null` until loaded (or if loading failed) — then only the legacy keys are sent.
 */
let affinityDims: AffinityDimensionsBySource | null = null;

export function setAffinityDimensions(dims: AffinityDimensionsBySource | null): void {
  affinityDims = dims;
}

/** The dimensions for an item from `source`; with no source, those of a single-source page. */
function dimsFor(source: string | undefined): AffinityDimension[] {
  if (!affinityDims) return [];
  if (source) return affinityDims[source] ?? [];
  const lists = Object.values(affinityDims);
  return lists.length === 1 ? lists[0] : [];
}

export function getHistory(): CustomerAction[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const all    = JSON.parse(raw) as CustomerAction[];
    const cutoff = Date.now() - TTL_MS;
    const fresh  = all.filter(a => !a.timestamp || a.timestamp >= cutoff);
    if (fresh.length !== all.length) localStorage.setItem(STORAGE_KEY, JSON.stringify(fresh));
    return fresh;
  } catch {
    return [];
  }
}

function record(action: CustomerAction): void {
  if (isPreviewMode()) return;   // the page creator's own clicks in the builder's preview
  try {
    const history = getHistory();
    const updated = [{ ...action, timestamp: Date.now() }, ...history].slice(0, MAX_HISTORY);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
  } catch { /* localStorage unavailable — silently skip */ }
}

export function recordSearch(query: string): void {
  const q = query.trim();
  if (q.length > 1) record({ type: 'search', query: q });
}

function toNumber(v: unknown): number | null {
  if (v == null || v === '') return null;
  const n = Number(v);
  return Number.isNaN(n) ? null : n;
}

/** ISP's default price split, used when an index has no per-index thresholds. */
function legacyPriceTier(price: number | null): CustomerAction['price_tier'] {
  if (price == null) return undefined;
  if (price < 30)   return 'budget';
  if (price <= 80)  return 'mid';
  return 'premium';
}

/**
 * The value ISP's context_boost would compute for `dim` on this document, so the
 * recorded action matches what ISP compares it against. Mirrors
 * isp/services/domain/context_service.py: price tiers from metadata price with the
 * index's budget_max/mid_max; generic `{field}_tier` from metadata with low_max/mid_max;
 * `type` from source_type; otherwise the doc field, then metadata (first item of a list).
 */
function dimValue(dim: AffinityDimension, item: Record<string, any>, meta: Record<string, any>): string | undefined {
  const derived = dim.derived_from;
  if (derived === 'price') {
    const p = toNumber(meta.price ?? item.price);
    if (p == null) return undefined;
    const budgetMax = toNumber(dim.thresholds?.budget_max) ?? 30;
    const midMax    = toNumber(dim.thresholds?.mid_max) ?? 80;
    return p < budgetMax ? 'budget' : p <= midMax ? 'mid' : 'premium';
  }
  if (dim.field === 'type') {
    return item.source_type || meta.type || undefined;
  }
  if (derived) {
    const n = toNumber(meta[derived] ?? item[derived]);
    const lowMax = toNumber(dim.thresholds?.low_max);
    const midMax = toNumber(dim.thresholds?.mid_max);
    if (n == null || lowMax == null || midMax == null) return undefined;
    return n < lowMax ? 'low' : n <= midMax ? 'mid' : 'high';
  }
  const raw = item[dim.field] || meta[dim.field];
  if (Array.isArray(raw)) return raw.length ? String(raw[0]) : undefined;
  if (raw == null || raw === '' || typeof raw === 'object') return undefined;
  return String(raw);
}

export function recordView(
  item: Record<string, any>,
  card: { price_field: string; badge_field: string; subtitle_field: string },
  source?: string,
): void {
  let meta: Record<string, any> = {};
  try {
    meta = item.metadata ? (typeof item.metadata === 'string' ? JSON.parse(item.metadata) : item.metadata) : {};
  } catch { /* malformed metadata */ }

  const get = (field: string) => (field ? (item[field] ?? meta[field]) : undefined) ?? undefined;

  // Legacy keys (PLP-style catalogs whose dimensions are category/manufacturer/…).
  const category     = meta.category     || item.category     || get(card.badge_field)    || undefined;
  const manufacturer = meta.manufacturer || item.manufacturer || get(card.subtitle_field) || undefined;
  const action: CustomerAction = {
    type:              'view',
    item_id:           item.id,
    item_type:         category,
    category,
    manufacturer,
    form_factor:       meta.form_factor  || item.form_factor  || undefined,
    price_tier:        legacyPriceTier(toNumber(get(card.price_field))),
    sub_category:      meta.sub_category || item.sub_category || undefined,
    compatible_device: meta.compatible_device || item.compatible_device || undefined,
    os_family:         meta.operating_system || item.operating_system || meta.os_family || item.os_family || undefined,
  };

  // Index-specific keys — these are what ISP actually reads. They override a legacy
  // key of the same name (e.g. price_tier with this index's own thresholds).
  for (const dim of dimsFor(source)) {
    if (dim.enabled === false || !dim.field) continue;
    const v = dimValue(dim, item, meta);
    if (v) (action as Record<string, unknown>)[dim.action_key || dim.field] = v;
  }

  record(action);
}
