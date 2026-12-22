// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { logImpressions, logClick } from '../repository/analyticsRepository.js';
import { isPreviewMode } from '../preview/previewMode.js';

export const sessionId = crypto.randomUUID();

export function recordImpressions(
  indexId: string,
  query:   string,
  items:   { doc_id: string; rank: number }[],
): void {
  if (isPreviewMode() || !query || !items.length) return;
  logImpressions(indexId, sessionId, query, items);
}

export function recordClick(
  indexId: string,
  query:   string,
  docId:   string,
  rank:    number,
): void {
  if (isPreviewMode()) return;
  logClick(indexId, sessionId, query, docId, rank);
}
