// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Built-in published styles must not use !important: inside a cascade layer it
 * reverses layer order, so custom CSS could no longer override it (docs/style.md §3).
 */
import { describe, it, expect } from 'vitest';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const DIRS = ['src/components/renderer', 'src/components/sections'];

describe('published component styles', () => {
  for (const dir of DIRS) {
    const files = readdirSync(dir, { recursive: true }).map(String).filter(f => f.endsWith('.svelte'));
    for (const file of files) {
      it(`${dir}/${file} has no !important`, () => {
        const style = readFileSync(join(dir, file), 'utf8').match(/<style[^>]*>([\s\S]*?)<\/style>/)?.[1] ?? '';
        expect(style).not.toMatch(/!\s*important/i);
      });
    }
  }
});
