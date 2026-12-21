// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Fixed synthetic catalogue for the e2e mock ISP. Deterministic: no randomness,
 * no external images (served by the mock as SVG).
 */
export const MOCK_PORT = Number(process.env.MOCK_ISP_PORT || 18901);
export const MOCK_URL  = `http://127.0.0.1:${MOCK_PORT}`;

const TYPES   = ['Planter', 'Houseplant', 'Tool', 'Soil'];
const VENDORS = ['Fern & Co', 'Leafline', 'Rootwell'];
const NAMES   = ['Ridge', 'Moss', 'Cedar', 'Willow', 'Basil', 'Clover', 'Juniper', 'Sage', 'Aspen', 'Ivy'];

export const PRODUCTS = Array.from({ length: 30 }, (_, i) => ({
  id:           `p${String(i + 1).padStart(2, '0')}`,
  title:        `${NAMES[i % NAMES.length]} ${TYPES[i % TYPES.length]} ${i + 1}`,
  price:        5 + ((i * 7) % 60) + 0.99,
  vendor:       VENDORS[i % VENDORS.length],
  product_type: TYPES[i % TYPES.length],
  in_stock:     i % 5 !== 3,
  images:       [`${MOCK_URL}/img/${i + 1}.svg`],
  url:          `https://example.com/products/p${i + 1}`,
  description:  `A sample ${TYPES[i % TYPES.length].toLowerCase()} used for screenshots.`,
}));

export const FACET_FIELDS = ['product_type', 'vendor'];

/** Products matching a query and filters (field → allowed values). */
export function matching(q, filters = {}) {
  const term = (q && q !== '*') ? q.toLowerCase() : '';
  return PRODUCTS.filter(p =>
    (!term || p.title.toLowerCase().includes(term) || p.product_type.toLowerCase().includes(term)) &&
    Object.entries(filters).every(([f, vals]) => !vals?.length || vals.some(v => valueMatches(p[f], v))),
  );
}

/** A filter value is an exact value, or a numeric range "a..b" (ISP's price bands). */
function valueMatches(actual, wanted) {
  const range = /^(\d+(?:\.\d+)?)\.\.(\d+(?:\.\d+)?)$/.exec(wanted);
  if (range && typeof actual === 'number') return actual >= Number(range[1]) && actual <= Number(range[2]);
  return String(actual) === wanted;
}

export function facetCounts(items) {
  const out = {};
  for (const f of FACET_FIELDS) {
    const counts = new Map();
    for (const p of items) counts.set(p[f], (counts.get(p[f]) ?? 0) + 1);
    out[f] = [...counts].map(([value, count]) => ({ value, count })).sort((a, b) => b.count - a.count || a.value.localeCompare(b.value));
  }
  return out;
}

/** A plain coloured tile with the product number — stable across runs. */
export function svgImage(n) {
  const hue = (Number(n) * 37) % 360;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 400 400">
<rect width="400" height="400" fill="hsl(${hue} 45% 82%)"/>
<circle cx="200" cy="190" r="90" fill="hsl(${hue} 40% 55%)"/>
<text x="200" y="350" font-family="sans-serif" font-size="40" text-anchor="middle" fill="#222">#${n}</text>
</svg>`;
}
