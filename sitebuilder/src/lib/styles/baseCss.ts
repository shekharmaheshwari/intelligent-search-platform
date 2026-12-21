// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { LAYER_ORDER } from './cssLayers.mjs';

/**
 * First CSS of every published or preview page: the layer order (so it holds
 * whatever order stylesheets load in) and the isp-base reset.
 */
export const BASE_CSS = `${LAYER_ORDER}
    @layer isp-base {
      /* Only this page's own elements, as before — components keep browser defaults they rely on. */
      html, body, body > p { box-sizing: border-box; margin: 0; padding: 0; }
      body { font-family: system-ui, sans-serif; }
    }`;
