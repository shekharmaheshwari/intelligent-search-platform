// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** npm run docs:styling — writes frontend/public/docs/styling.html. */
import { writeFileSync } from 'node:fs';
import { OUT, docsShell, renderStylingReference } from './stylingReference';

writeFileSync(OUT, renderStylingReference(docsShell()));
console.log(`wrote ${OUT}`);
