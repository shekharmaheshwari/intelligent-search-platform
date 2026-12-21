// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import { defineConfig } from 'astro/config';
import svelte, { vitePreprocess } from '@astrojs/svelte';
import node   from '@astrojs/node';
import { layerPreprocess } from './src/lib/styles/cssLayers.mjs';

export default defineConfig({
  // Published components' styles go in the isp-sections cascade layer (docs/style.md §4.5).
  integrations: [svelte({ preprocess: [vitePreprocess(), layerPreprocess()] })],
  output:  'server',
  adapter: node({ mode: 'standalone' }),
  server:  { port: 4321 },
});
