// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** HTTP calls for product pages, one function per endpoint. No state, no logic. */
import { authHeaders, markUnauthorized } from '../auth.js';
import { ApiError } from '../repository/ispRepository.js';
import type { PdpProduct, PdpSourceField } from './pdpTypes.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';
const enc = encodeURIComponent;

/** What ISP's PDP tab allows for an index (builder only; needs the ISP login). */
export interface PdpSource {
  enabled:  boolean;
  fields:   PdpSourceField[];
  sampleId: string;
}

async function getJson<T>(url: string, auth: boolean): Promise<T> {
  const res = await fetch(url, auth ? { headers: authHeaders() } : undefined);
  if (!res.ok) {
    if (res.status === 401) markUnauthorized();
    let detail = '';
    try { const d = (await res.json()).detail; if (typeof d === 'string') detail = d; } catch { /* not JSON */ }
    throw new ApiError(res.status, detail || `ISP GET ${url} → HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchPdpSource(indexId: string): Promise<PdpSource> {
  const raw = await getJson<{ enabled: boolean; sample_id: string; fields: (PdpSourceField & { enabled: boolean })[] }>(
    `${BASE}/v1/indexes/${enc(indexId)}/pdp-config`, true,
  );
  return {
    enabled:  raw.enabled,
    sampleId: raw.sample_id,
    fields:   raw.fields.filter(f => f.enabled).map(({ name, label, type }) => ({ name, label, type })),
  };
}

/** One product as shoppers get it (public, no login). */
export function fetchProduct(indexId: string, docId: string): Promise<PdpProduct> {
  return getJson<PdpProduct>(`${BASE}/v1/indexes/${enc(indexId)}/products/${enc(docId)}`, false);
}
