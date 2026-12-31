// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/** Which top-level panel is currently visible in App.svelte. */
export type View = 'dashboard' | 'detail' | 'create' | 'configure' | 'extensions' | 'settings' | 'analytics' | 'payments' | 'agent' | 'pipeline';

/** Global UI state held in the ``appStateStore`` Svelte store. */
export interface AppState {
  view: View;
  selectedIndexId: string | null;
  /** Pipeline open in the ``pipeline`` view; ``null`` there means a new, unsaved one. */
  selectedPipelineId?: string | null;
  detailTab: 'overview' | 'connector' | 'mapping' | 'documents' | 'search' | 'api' | 'suggestions' | 'personalisation' | 'boost-rules';
}
