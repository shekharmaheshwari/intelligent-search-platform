// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Order data as the ISP API returns it. Amounts are integers in the currency's minor unit. */

export interface Store { id: string; name: string; index_ids: string[] }

export interface OrderLine { line_id: string; index_id: string; doc_id: string; title: string; quantity: number; unit_price: number }

export interface Order {
  id: string; store_id: string; connection_id: string; cart_id?: string; page_id: string; currency: string;
  prices_include_tax: boolean; items_amount: number; discount: number; tax_included: number;
  tax_added: number; shipping: number; total: number; provider_total: number | null;
  payment_status: string; attempt_status: string; needs_review: boolean; review_reason: string;
  late_payment: boolean; created_at: string; lines: OrderLine[]; item_count?: number;
  provider_payment_id?: string; provider_mode?: string;
}

/** One page of /orders/search results; total counts every match, for paging. */
export interface OrderPage { items: Order[]; total: number; offset: number; limit: number }
