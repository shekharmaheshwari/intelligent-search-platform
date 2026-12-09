// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * The builder's "search" picker holds one value for "index X" or "pipeline Y":
 * `index:<id>` / `pipeline:<id>` ('' = nothing chosen yet).
 */
import type { PageConfig } from '../types.js';

export type SourceChoice = { kind: 'index' | 'pipeline'; id: string } | null;

export function choiceValue(cfg: Pick<PageConfig, 'index_id' | 'pipeline_id'>): string {
  if (cfg.pipeline_id) return `pipeline:${cfg.pipeline_id}`;
  if (cfg.index_id) return `index:${cfg.index_id}`;
  return '';
}

export function parseChoice(value: string): SourceChoice {
  const m = /^(index|pipeline):(.+)$/.exec(value);
  return m ? { kind: m[1] as 'index' | 'pipeline', id: m[2] } : null;
}

/** Config fields for a choice: exactly one of index_id / pipeline_id is set. */
export function sourcePatch(choice: SourceChoice): Pick<PageConfig, 'index_id' | 'pipeline_id'> {
  return {
    index_id:    choice?.kind === 'index' ? choice.id : '',
    pipeline_id: choice?.kind === 'pipeline' ? choice.id : '',
  };
}
