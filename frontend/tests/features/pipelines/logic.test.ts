// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { formatFixedFilter, parseFixedFilter } from '../../../src/features/pipelines/fixedFilter';
import { cardFor, cardText, fieldPaths, resolvePath } from '../../../src/features/pipelines/cardMapping';

describe('fixed filter text', () => {
  it('parses single values, lists and && clauses', () => {
    expect(parseFixedFilter('in_stock:=true && brand:=[Aurora, Nova]')).toEqual({
      value: { in_stock: ['true'], brand: ['Aurora', 'Nova'] }, error: null,
    });
    expect(parseFixedFilter('   ')).toEqual({ value: {}, error: null });
  });

  it.each([
    ['brand=Aurora', /field:=value/],
    ['brand:=[Aurora', /Missing \]/],
    ['brand:=[ ]', /No value/],
    ['a:=1 && a:=2', /twice/],
    ['a:=1 &&', /field:=value/],
  ])('rejects %s', (text, msg) => {
    const r = parseFixedFilter(text);
    expect(r.error).toMatch(msg);
    expect(r.value).toEqual({});
  });

  it('reads backtick-quoted values literally', () => {
    expect(parseFixedFilter('brand:=[`Acme, Inc`, Nova] && size:=`10 && up`').value)
      .toEqual({ brand: ['Acme, Inc', 'Nova'], size: ['10 && up'] });
    expect(parseFixedFilter('brand:=[`Acme, Inc]').error).toMatch(/not closed/);
    expect(parseFixedFilter('brand:=Ac`me').error).toMatch(/not closed/);
    expect(parseFixedFilter('brand:=Ac`m`e').error).toMatch(/Wrap the whole value/);
  });

  it('round-trips values with delimiters unchanged', () => {
    const tricky = {
      brand: ['Acme, Inc', 'Nova'],
      model: ['[Pro]', 'Max]'],
      note: ['10 && up'],
      spaced: [' padded '],
      plain: ['true'],
    };
    const text = formatFixedFilter(tricky);
    expect(parseFixedFilter(text)).toEqual({ value: tricky, error: null });
    // and again after one more load/save cycle
    expect(formatFixedFilter(parseFixedFilter(text).value)).toBe(text);
  });

  it('formats back to text that parses to the same filter', () => {
    const filter = { in_stock: ['true'], brand: ['Aurora', 'Nova'], empty: [] };
    const text = formatFixedFilter(filter);
    expect(text).toBe('in_stock:=true && brand:=[Aurora, Nova]');
    expect(parseFixedFilter(text).value).toEqual({ in_stock: ['true'], brand: ['Aurora', 'Nova'] });
  });
});

describe('card mapping (mirrors backend mapping.py)', () => {
  const doc = { name: 'Pad', price: { amount: 39 }, images: [{ url: 'a.png' }, { url: 'b.png' }], title: 'T', vec: [1] };

  it('resolves dot paths and list indexes', () => {
    expect(resolvePath(doc, 'price.amount')).toBe(39);
    expect(resolvePath(doc, 'images[1].url')).toBe('b.png');
    expect(resolvePath(doc, 'images[5].url')).toBeUndefined();
    expect(resolvePath(doc, 'price.amount.x')).toBeUndefined();
    expect(resolvePath(doc, '')).toBeUndefined();
    expect(resolvePath(doc, 'bad[x]')).toBeUndefined();
  });

  it('falls back to same-named fields for unmapped roles', () => {
    const card = cardFor(doc, { title: 'name', price: 'price.amount', image: 'images[0].url', badge: '' });
    expect(card).toMatchObject({ title: 'Pad', price: 39, image: 'a.png', badge: undefined, url: undefined });
    expect(cardFor(doc, {}).title).toBe('T');
  });

  it('suggests leaf paths without vectors', () => {
    expect(fieldPaths(doc)).toEqual(['images[0].url', 'name', 'price.amount', 'title']);
  });

  it('renders card values as short text', () => {
    expect(cardText(['x', 'y'])).toBe('x');
    expect(cardText(12)).toBe('12');
    expect(cardText({ a: 1 })).toBe('');
    expect(cardText(undefined)).toBe('');
  });
});
