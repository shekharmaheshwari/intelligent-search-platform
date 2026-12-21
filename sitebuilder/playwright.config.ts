// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Site Builder e2e tests: published pages rendered against a mock ISP
 * (e2e/mock-isp), screenshotted at desktop, tablet and mobile widths.
 *
 *   npm run e2e                 run (builds into dist-e2e first)
 *   npm run e2e:update          re-record screenshot baselines
 */
import { defineConfig, devices } from '@playwright/test';

const MOCK_PORT = 18901;
const APP_PORT  = 4399;
const MOCK_URL  = `http://127.0.0.1:${MOCK_PORT}`;

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  expect: {
    // Fails on more than ~0.1% of pixels changed; anti-aliasing noise stays under it.
    toHaveScreenshot: { maxDiffPixelRatio: 0.001, animations: 'disabled', caret: 'hide' },
  },
  snapshotPathTemplate: '{testDir}/__screenshots__/{testFilePath}/{arg}-{projectName}{ext}',
  use: {
    baseURL: `http://127.0.0.1:${APP_PORT}`,
    colorScheme: 'light',
    locale: 'en-US',
    timezoneId: 'UTC',
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } } },
    { name: 'tablet',  use: { ...devices['Desktop Chrome'], viewport: { width: 768,  height: 1024 } } },
    { name: 'mobile',  use: { ...devices['Desktop Chrome'], viewport: { width: 375,  height: 812 }, hasTouch: true } },
  ],
  webServer: [
    {
      command: 'node e2e/mock-isp/server.mjs',
      url: `${MOCK_URL}/health`,
      env: { MOCK_ISP_PORT: String(MOCK_PORT) },
      reuseExistingServer: !process.env.CI,
    },
    {
      command: 'npx astro build --config e2e/astro.e2e.config.mjs && node dist-e2e/dist/server/entry.mjs',
      url: `http://127.0.0.1:${APP_PORT}/`,
      env: {
        PUBLIC_ISP_API_URL:   MOCK_URL,
        ISP_API_INTERNAL_URL: MOCK_URL,
        HOST: '127.0.0.1',
        PORT: String(APP_PORT),
      },
      timeout: 180_000,
      reuseExistingServer: !process.env.CI,
    },
  ],
});
