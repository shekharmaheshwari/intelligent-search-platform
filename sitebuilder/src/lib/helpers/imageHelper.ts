// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
const FALLBACK_FIELDS = ['image', 'image_url', 'images', 'thumbnail', 'photo', 'img'];

export function getImageUrl(item: Record<string, any>, field: string): string {
  const meta: Record<string, any> = item.metadata
    ? (typeof item.metadata === 'string' ? JSON.parse(item.metadata) : item.metadata)
    : {};

  const resolve = (v: unknown): string => {
    if (!v) return '';
    if (Array.isArray(v)) return String(v[0] ?? '');
    if (typeof v === 'string') return v.split(',')[0].trim();
    return '';
  };

  const primary = resolve(item[field] ?? meta[field]);
  if (primary) return primary;

  for (const f of FALLBACK_FIELDS) {
    const fb = resolve(item[f] ?? meta[f]);
    if (fb) return fb;
  }
  return '';
}
