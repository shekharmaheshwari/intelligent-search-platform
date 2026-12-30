// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/** One field the product page API can return, as saved. */
export interface PdpField {
  name: string;
  label: string;
  enabled: boolean;
}

/** A row of the PDP tab: a saved or discovered field plus what the documents show. */
export interface PdpFieldRow extends PdpField {
  /** text | number | bool | list | object; '' when no sample document has it. */
  type: string;
  sample: string;
  /** Saved earlier, but no sample document has it now. */
  missing: boolean;
}

/** ``GET /indexes/{id}/pdp-config``. */
export interface PdpState {
  enabled: boolean;
  fields: PdpFieldRow[];
  /** A document id to preview the public response with ('' when the index is empty). */
  sample_id: string;
}

/** ``PUT /indexes/{id}/pdp-config``. */
export interface PdpConfigBody {
  enabled: boolean;
  fields: PdpField[];
}

/** ``GET /indexes/{id}/products/{docId}`` (public). */
export interface PdpProductResponse {
  index_id: string;
  product: Record<string, unknown>;
  labels: Record<string, string>;
}
