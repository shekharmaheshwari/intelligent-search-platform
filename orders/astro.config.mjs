// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { defineConfig } from 'astro/config';
import svelte from '@astrojs/svelte';

// Static app: everything runs in the browser against the ISP API.
export default defineConfig({
  integrations: [svelte()],
  output: 'static',
  server: { port: 4323 },
});
