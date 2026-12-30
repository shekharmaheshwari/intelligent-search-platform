import { describe, it, expect, beforeEach } from 'vitest';
import { productHref, rememberSearch, backTrail } from '../../src/lib/pdp/pdpLinks';
import { productJsonLd, productTitle } from '../../src/lib/pdp/pdpSeo';
import { defaultDesign } from '../../src/lib/pdp/pdpDesign';
import { defaultPageConfig } from '../../src/lib/types';
import type { PageConfig } from '../../src/lib/types';

const on = { ...defaultDesign(), enabled: true };
const single = (enabled: boolean): PageConfig => ({ ...defaultPageConfig(), index_id: 'shop', pdp: { ...on, enabled } });
const pipeline = (): PageConfig => ({ ...defaultPageConfig(), index_id: '', pipeline_id: 'p1', tabs: { tech: { pdp: on }, fashion: {} } } as PageConfig);

describe('productHref', () => {
  it('links to the page product route when the design is on', () => {
    expect(productHref(single(true), 'pg', { id: 'a/b 1' })).toBe('/p/pg/product?i=shop&d=a%2Fb%201');
  });
  it('is empty when the design is off, in the preview (no page id) or without an id', () => {
    expect(productHref(single(false), 'pg', { id: '1' })).toBe('');
    expect(productHref(single(true), '', { id: '1' })).toBe('');
    expect(productHref(single(true), 'pg', {})).toBe('');
  });
  it('uses each pipeline item its own source tab design', () => {
    expect(productHref(pipeline(), 'pg', { id: '1', __source: 'tech' })).toBe('/p/pg/product?i=tech&d=1');
    expect(productHref(pipeline(), 'pg', { id: '2', __source: 'fashion' })).toBe('');
  });
});

describe('back and the breadcrumb', () => {
  beforeEach(() => sessionStorage.clear());
  const pipe = { pipeline: true, indexId: 'tech' };

  it('goes back to the tab and search the shopper left from', () => {
    rememberSearch('pg', '?q=phone&tab=tech', { key: 'tech', label: 'Tech' });
    expect(backTrail('pg', 'Everyday Store', pipe)).toEqual({
      back: '/p/pg?q=phone&tab=tech',
      crumbs: [{ label: 'Everyday Store', href: '/p/pg?q=phone' }, { label: 'Tech', href: '/p/pg?q=phone&tab=tech' }],
    });
  });

  it('shows only the store on a page built on one index', () => {
    rememberSearch('pg', '?q=mug');
    expect(backTrail('pg', 'Shop', { pipeline: false, indexId: 'i1' })).toEqual({ back: '/p/pg?q=mug', crumbs: [{ label: 'Shop', href: '/p/pg?q=mug' }] });
  });

  it('opened from a shared link, goes back to the product’s own tab', () => {
    expect(backTrail('pg', 'Store', pipe)).toEqual({ back: '/p/pg?tab=tech', crumbs: [{ label: 'Store', href: '/p/pg' }] });
    expect(backTrail('pg', 'Store', { pipeline: false, indexId: 'i1' }).back).toBe('/p/pg');
  });

  it('ignores anything that is not a query string, and broken storage', () => {
    rememberSearch('pg', '//evil.test', { key: 'x', label: 'X' });
    expect(backTrail('pg', 'Store', pipe).back).toBe('/p/pg');
    sessionStorage.setItem('isp-pdp-back:pg', '{not json');
    expect(backTrail('pg', 'Store', pipe).back).toBe('/p/pg?tab=tech');
  });
});

describe('productJsonLd', () => {
  it('describes the product and cannot close the script tag', () => {
    const ld = productJsonLd({ id: '7', title: 'Mug </script>', price: 12.5, in_stock: true, images: ['https://cdn.test/a.jpg'] }, 'https://s.test/p/x');
    expect(ld).not.toContain('</script>');
    const data = JSON.parse(ld);
    expect(data.name).toBe('Mug </script>');
    expect(data.offers.price).toBe('12.50');
    expect(data.offers.availability).toBe('https://schema.org/InStock');
    expect(productTitle({ name: 'Bowl' })).toBe('Bowl');
  });
});
