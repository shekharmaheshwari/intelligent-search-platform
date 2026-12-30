// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { req } from '../../lib/http';
import type { PdpConfigBody, PdpProductResponse, PdpState } from './types';

const enc = encodeURIComponent;

/** HTTP calls for the product page API settings, one method per endpoint. No state, no logic. */
export class PdpRepository {
  getConfig(indexId: string): Promise<PdpState> {
    return req(`/indexes/${enc(indexId)}/pdp-config`);
  }

  saveConfig(indexId: string, body: PdpConfigBody): Promise<PdpState> {
    return req(`/indexes/${enc(indexId)}/pdp-config`, { method: 'PUT', body: JSON.stringify(body) });
  }

  /** The public product response, exactly as a storefront gets it. */
  getProduct(indexId: string, docId: string): Promise<PdpProductResponse> {
    return req(`/indexes/${enc(indexId)}/products/${enc(docId)}`);
  }
}

export const pdpRepository = new PdpRepository();
