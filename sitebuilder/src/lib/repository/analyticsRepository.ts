// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { authHeaders } from '../auth.js';

const BASE = import.meta.env.PUBLIC_ISP_API_URL ?? 'http://localhost:8001';

export function logImpressions(
  indexId:   string,
  sessionId: string,
  query:     string,
  items:     { doc_id: string; rank: number }[],
): void {
  fetch(`${BASE}/v1/analytics/impressions`, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body:    JSON.stringify({ index_id: indexId, session_id: sessionId, query, source: 'plp', items }),
  }).catch(() => {});
}

export function logClick(
  indexId:   string,
  sessionId: string,
  query:     string,
  docId:     string,
  rank:      number,
): void {
  fetch(`${BASE}/v1/analytics/click`, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body:    JSON.stringify({ index_id: indexId, session_id: sessionId, query, doc_id: docId, rank, source: 'plp' }),
  }).catch(() => {});
}
