// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { defineConfig } from 'astro/config';
import svelte from '@astrojs/svelte';
import node   from '@astrojs/node';

export default defineConfig({
  integrations: [svelte()],
  output:  'server',
  adapter: node({ mode: 'standalone' }),
  server:  { port: 4321 },
});
