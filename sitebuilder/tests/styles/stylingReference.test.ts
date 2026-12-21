// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { OUT, docsShell, renderStylingReference } from '../../scripts/stylingReference';

describe('styling reference page', () => {
  it('is up to date with stylingApi.ts (run npm run docs:styling)', () => {
    expect(readFileSync(OUT, 'utf8')).toBe(renderStylingReference(docsShell()));
  });
});
