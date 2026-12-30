// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Search-engine data for a storefront product page (title, description, JSON-LD). */
import { asText, images, isTrue } from './pdpValues.js';

type Product = Record<string, unknown>;

export function productTitle(p: Product): string {
  return asText(p.title ?? p.name ?? '');
}

export function productDescription(p: Product): string {
  return asText(p.description ?? p.content ?? '').slice(0, 160);
}

/** schema.org Product as a string safe to put inside a <script> tag. */
export function productJsonLd(p: Product, url: string): string {
  const price = Number(p.price);
  const data: Record<string, unknown> = {
    '@context': 'https://schema.org',
    '@type': 'Product',
    name: productTitle(p),
    description: productDescription(p) || undefined,
    image: images(p.images ?? p.image ?? p.image_url),
    brand: asText(p.brand ?? p.vendor ?? '') ? { '@type': 'Brand', name: asText(p.brand ?? p.vendor) } : undefined,
    sku: asText(p.id ?? '') || undefined,
    offers: Number.isFinite(price) && p.price !== '' && p.price != null ? {
      '@type': 'Offer', url, price: price.toFixed(2),
      priceCurrency: asText(p.currency ?? '') || 'USD',
      availability: p.in_stock == null ? undefined
        : `https://schema.org/${isTrue(p.in_stock) ? 'InStock' : 'OutOfStock'}`,
    } : undefined,
  };
  return JSON.stringify(data).replace(/</g, '\\u003c');
}
