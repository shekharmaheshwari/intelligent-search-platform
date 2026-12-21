// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Built-in theme packages (docs/style.md §5). The backend test suite runs each
 * through the same validation as an import (tests/services/infra/test_site_themes.py).
 */
import type { ThemePackage } from '../lib/themes/package.js';
import defaultTheme from './default.json';
import minimal from './minimal.json';
import bold from './bold.json';
import garden from './garden.json';
import midnight from './midnight.json';

export const PRESETS: ThemePackage[] = [defaultTheme, minimal, bold, garden, midnight] as ThemePackage[];
