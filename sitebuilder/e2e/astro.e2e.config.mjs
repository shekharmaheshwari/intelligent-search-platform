// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
// Build for e2e tests into its own folder, so `dist/` is left alone.
import base from '../astro.config.mjs';

export default { ...base, outDir: './dist-e2e' };
