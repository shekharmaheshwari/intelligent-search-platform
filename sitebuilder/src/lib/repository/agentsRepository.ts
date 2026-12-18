// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * AI agent access for a Site Builder page (`/v1/pages/{id}/agents`, admin).
 * When on, shopping agents can search the page's index through a public,
 * read-only MCP endpoint, and find it from the page's discovery document.
 */
import { authHeaders, markUnauthorized } from '../auth.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

export interface AgentAccess {
  page_id:               string;
  enabled:               boolean;
  supported:             boolean;
  reason:                string;
  mcp_url:               string;
  discovery_url:         string;
  page_url:              string;
  tools:                 string[];
  rate_limit_per_minute: number;
}

async function _request(method: string, pageId: string, body?: unknown): Promise<AgentAccess> {
  const res = await fetch(`${BASE}/v1/pages/${encodeURIComponent(pageId)}/agents`, {
    method,
    headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...authHeaders() },
    body:    body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    if (res.status === 401) markUnauthorized();
    let detail = '';
    try { const d = (await res.json()).detail; if (typeof d === 'string') detail = d; } catch { /* not JSON */ }
    throw new Error(detail || `AI agent access → HTTP ${res.status}`);
  }
  return res.json() as Promise<AgentAccess>;
}

export const fetchAgentAccess = (pageId: string) => _request('GET', pageId);
export const setAgentAccess   = (pageId: string, enabled: boolean) => _request('PUT', pageId, { enabled });
