// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Minimal stand-in for the ISP API, for Site Builder e2e tests. Serves the
 * fixture pages and answers the public search, facet, suggestion, pipeline and
 * chat endpoints from a fixed catalogue, so screenshots are deterministic.
 *
 *   node e2e/mock-isp/server.mjs        (port MOCK_ISP_PORT, default 18901)
 */
import http from 'node:http';
import { MOCK_PORT, PRODUCTS, matching, facetCounts, svgImage } from './catalog.mjs';
import { PAGES, STYLE_PAGES, INDEX_ID, PIPELINE_ID } from '../fixtures/pages.mjs';
import { VARIANT_PAGES } from '../fixtures/variants.mjs';
import { SITE, SITE_PAGES } from '../fixtures/sites.mjs';

const SOURCES = [
  { key: 'src_plants', label: 'Plants', types: ['Houseplant', 'Soil'] },
  { key: 'src_gear',   label: 'Gear',   types: ['Planter', 'Tool'] },
];
const CARD_MAPPING = { title: 'title', price: 'price', image: 'images', subtitle: 'vendor', badge: 'product_type', url: 'url' };

const json = (res, status, body) => {
  res.writeHead(status, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
  res.end(JSON.stringify(body));
};

const sse = (res, events) => {
  res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Access-Control-Allow-Origin': '*' });
  for (const e of events) res.write(`data: ${JSON.stringify(e)}\n\n`);
  res.end('data: [DONE]\n\n');
};

const readBody = req => new Promise(resolve => {
  let raw = '';
  req.on('data', c => { raw += c; });
  req.on('end', () => { try { resolve(raw ? JSON.parse(raw) : {}); } catch { resolve({}); } });
});

const pageOf = (items, page = 1, perPage = 12) => items.slice((page - 1) * perPage, page * perPage);

function indexSearch(body) {
  const items = matching(body.q, body.filters);
  const page  = body.page ?? 1;
  return {
    hits:  pageOf(items, page, body.per_page ?? 12).map(document => ({ document, text_match: 1 })),
    found: items.length,
    page,
    facet_counts: facetCounts(items),
  };
}

function pipelineSearch(body) {
  const tab     = body.tab ?? 'all';
  const source  = SOURCES.find(s => s.key === tab);
  const sourceOf = p => SOURCES.find(s => s.types.includes(p.product_type)).key;
  const all     = matching(body.q, body.filters);
  const items   = source ? all.filter(p => sourceOf(p) === source.key) : all;
  const page    = body.page ?? 1;
  const counts  = facetCounts(items);
  return {
    active_tab: tab,
    tabs: [
      { key: 'all', label: 'All', found: all.length, error: null },
      ...SOURCES.map(s => ({ key: s.key, label: s.label, found: all.filter(p => sourceOf(p) === s.key).length, error: null })),
    ],
    hits: pageOf(items, page, body.per_page ?? 12).map(p => ({
      document: p,
      _source:  sourceOf(p),
      _card:    { title: p.title, price: p.price, image: p.images[0], subtitle: p.vendor, badge: p.product_type, url: p.url },
    })),
    found: items.length,
    page,
    facet_counts: Object.entries(counts).map(([field_name, c]) => ({ field_name, counts: c })),
    max_page: null,
  };
}

async function handle(req, res) {
  const url  = new URL(req.url, 'http://mock');
  const path = url.pathname;

  if (req.method === 'OPTIONS') {
    res.writeHead(204, {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Headers': '*',
      'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
    });
    return res.end();
  }

  let m;
  if ((m = path.match(/^\/img\/(\d+)\.svg$/))) {
    res.writeHead(200, { 'Content-Type': 'image/svg+xml', 'Access-Control-Allow-Origin': '*' });
    return res.end(svgImage(m[1]));
  }
  if ((m = path.match(/^\/v1\/pages\/([^/]+)\/public$/))) {
    const key = decodeURIComponent(m[1]);
    const config = PAGES[key] ?? STYLE_PAGES[key] ?? VARIANT_PAGES[key];
    return config
      ? json(res, 200, { id: m[1], index_id: config.index_id, pipeline_id: config.pipeline_id, slug: m[1], config, url: '' })
      : json(res, 404, { detail: 'Page not found' });
  }
  if ((m = path.match(/^\/v1\/sites\/([^/]+)\/(home|pages\/([^/]+))\/public$/))) {
    if (m[1] !== SITE.slug && m[1] !== SITE.id) return json(res, 404, { detail: 'Site not found' });
    const p = m[2] === 'home' ? SITE_PAGES[SITE.config.home_page_id] : SITE_PAGES[decodeURIComponent(m[3])];
    if (!p) return json(res, 404, { detail: 'Page not found in this site' });
    return json(res, 200, { site: SITE, page: p, search_path: `/s/${SITE.slug}/${SITE.config.search_page_id}`, search_source: { index_id: INDEX_ID },
                            cache_key: `k-${p.id}` });
  }
  if (path === `/v1/indexes/${INDEX_ID}/search/public` && req.method === 'POST') return json(res, 200, indexSearch(await readBody(req)));
  if (path === `/v1/indexes/${INDEX_ID}/search/image/public`) return json(res, 200, { enabled: false });
  if (path === `/v1/indexes/${INDEX_ID}/facets`) return json(res, 200, { facets: facetCounts(PRODUCTS) });
  if (path === `/v1/indexes/${INDEX_ID}`) return json(res, 200, { id: INDEX_ID, name: 'E2E', affinity_dimensions: [] });
  if (path === `/v1/indexes/${INDEX_ID}/search/overview`) return sse(res, [{ type: 'skipped', reason: 'disabled' }]);
  if (path === `/v1/indexes/${INDEX_ID}/chat`) {
    return sse(res, [
      { type: 'text', content: 'Here are two easy picks.' },
      { type: 'products', products: PRODUCTS.slice(0, 2) },
    ]);
  }
  if (path === '/v1/suggest') {
    const q = (url.searchParams.get('q') || '').toLowerCase();
    const suggestions = [...new Set(PRODUCTS.map(p => p.product_type.toLowerCase()))]
      .filter(t => t.startsWith(q)).map(text => ({ text, type: 'query', score: 1 }));
    return json(res, 200, { suggestions });
  }
  if (path === `/v1/pipelines/${PIPELINE_ID}/public`) {
    return json(res, 200, {
      id: PIPELINE_ID, slug: PIPELINE_ID, name: 'E2E pipeline', description: '',
      tabs: [{ key: 'all', label: 'All' }, ...SOURCES.map(s => ({ key: s.key, label: s.label, card_mapping: CARD_MAPPING }))],
      default_tab: 'all',
    });
  }
  if (path === `/v1/pipelines/${PIPELINE_ID}/search/public` && req.method === 'POST') return json(res, 200, pipelineSearch(await readBody(req)));
  if (path.startsWith('/v1/analytics/')) return json(res, 200, { ok: true });
  if (path === '/health') return json(res, 200, { ok: true });

  console.warn(`[mock-isp] unhandled ${req.method} ${path}`);
  return json(res, 404, { detail: `mock: no route for ${req.method} ${path}` });
}

http.createServer((req, res) => {
  handle(req, res).catch(e => { console.error(e); json(res, 500, { detail: String(e) }); });
}).listen(MOCK_PORT, '127.0.0.1', () => console.log(`[mock-isp] listening on ${MOCK_PORT}`));
