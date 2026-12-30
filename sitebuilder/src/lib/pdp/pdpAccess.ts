// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Whether a published page may show products from an index on its product
 * page: the index is the page's own, or an enabled source of its pipeline now
 * (a design left on a tab whose source was removed or turned off doesn't
 * count), and the design for it is on.
 */
import { designFor } from './pdpDesign.js';
import type { PageConfig } from '../types.js';

/** sourceTabs: the pipeline's public tab keys now (enabled source index ids, maybe 'all'). */
export function servesProducts(config: PageConfig, indexId: string, sourceTabs: string[] = []): boolean {
  if (!indexId || indexId === 'all') return false;
  const owns = config.pipeline_id ? sourceTabs.includes(indexId) : config.index_id === indexId;
  return owns && designFor(config, indexId).enabled;
}
