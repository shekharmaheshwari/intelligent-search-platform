// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { leavesOpenPipeline, searchToState, stateToSearch } from '../../../src/components/layout/App.helpers';
import type { AppState } from '../../../src/lib/types';

describe('pipeline URLs', () => {
  it('round-trips an open pipeline and a new one', () => {
    const open = stateToSearch({ view: 'pipeline', selectedIndexId: null, detailTab: 'overview', selectedPipelineId: 'p1' });
    expect(open).toBe('?view=pipeline&pipeline=p1');
    expect(searchToState(open)).toEqual({ view: 'pipeline', selectedIndexId: null, selectedPipelineId: 'p1' });
    expect(stateToSearch({ view: 'pipeline', selectedIndexId: null, detailTab: 'overview', selectedPipelineId: null }))
      .toBe('?view=pipeline');
    expect(searchToState('?view=pipeline').selectedPipelineId).toBeNull();
  });
});

describe('leaving the pipeline editor (Back/Forward)', () => {
  const editing: AppState = { view: 'pipeline', selectedIndexId: null, detailTab: 'overview', selectedPipelineId: 'p1' };

  it('needs a confirmation when the target closes the open pipeline', () => {
    expect(leavesOpenPipeline(editing, 'p1', searchToState('?view=settings'))).toBe(true);
    expect(leavesOpenPipeline(editing, 'p1', searchToState('?view=pipeline&pipeline=p2'))).toBe(true);
    expect(leavesOpenPipeline(editing, 'p1', searchToState('?view=pipeline'))).toBe(true);
  });

  it('does not when the pipeline stays open or none is open', () => {
    expect(leavesOpenPipeline(editing, 'p1', searchToState('?view=pipeline&pipeline=p1'))).toBe(false);
    const fresh = { ...editing, selectedPipelineId: null };
    expect(leavesOpenPipeline(fresh, null, searchToState('?view=pipeline'))).toBe(false);
    expect(leavesOpenPipeline({ ...editing, view: 'settings' }, null, searchToState('?index=x'))).toBe(false);
  });

  it('opens the Payments page (also linked from the Site Builder)', () => {
    expect(searchToState('?view=payments')).toEqual({ view: 'payments', selectedIndexId: null });
  });
});
