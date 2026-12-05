// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
const FALLBACK_FIELDS = ['image', 'image_url', 'images', 'thumbnail', 'photo', 'img'];

// Catalog feeds list a product's images in no fixed order, and some entries are
// "what's in the box" or side shots. Rank by file name so the card shows the
// product itself; ties keep the feed's order.
const IMAGE_RANK: Array<[RegExp, number]> = [
  // Keywords must start a word ("-back", "_box") so colours like "Black" don't match.
  [/(?:^|[-_.\s])thumb/i, 0],
  [/(?:^|[-_.\s])(?:front|main|primary|hero)/i, 1],
  [/(?:^|[-_.\s])(?:left|right|side|back|box|inbox)/i, 3],
];

function imageRank(url: string): number {
  const name = url.split(/[?#]/)[0].split('/').pop() ?? '';
  for (const [re, rank] of IMAGE_RANK) if (re.test(name)) return rank;
  return 2;
}

export function pickPrimaryImage(urls: string[]): string {
  let best = '';
  let bestRank = Infinity;
  for (const u of urls) {
    const r = imageRank(u);
    if (r < bestRank) { best = u; bestRank = r; }
  }
  return best;
}

export function getImageUrl(item: Record<string, any>, field: string): string {
  const meta: Record<string, any> = item.metadata
    ? (typeof item.metadata === 'string' ? JSON.parse(item.metadata) : item.metadata)
    : {};

  const resolve = (v: unknown): string => {
    if (!v) return '';
    const list = Array.isArray(v) ? v.map(x => String(x ?? '').trim())
               : typeof v === 'string' ? v.split(',').map(s => s.trim())
               : [];
    return pickPrimaryImage(list.filter(Boolean));
  };

  const primary = resolve(item[field] ?? meta[field]);
  if (primary) return primary;

  for (const f of FALLBACK_FIELDS) {
    const fb = resolve(item[f] ?? meta[f]);
    if (fb) return fb;
  }
  return '';
}
