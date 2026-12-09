// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/**
 * State for the pipeline editor: the pipeline list, the one being edited
 * (``saved`` as stored, ``draft`` with unsaved edits), and its save state.
 *
 * Components call these methods and read the state; edits are the pure
 * functions in ``draft.ts`` passed to ``edit``.
 */
import { StoreBase } from '../../lib/stores/StoreBase';
import { ApiError } from '../../lib/http';
import { emptyDraft, fromRecord, toBody, type PipelineDraft } from './draft';
import { pipelineRepository } from './PipelineRepository';
import type { PipelineRecord } from './types';

/** ``sources`` | ``search`` | ``api`` | a source's index id. */
export type EditorTab = string;

export interface PipelinesState {
  list: PipelineRecord[];
  listLoading: boolean;
  listError: string;
  /** Id of the open pipeline; ``null`` with a draft means "new, not saved yet". */
  openId: string | null;
  saved: PipelineRecord | null;
  draft: PipelineDraft | null;
  tab: EditorTab;
  loading: boolean;
  saving: boolean;
  errors: string[];
}

const initial = (): PipelinesState => ({
  list: [], listLoading: false, listError: '',
  openId: null, saved: null, draft: null, tab: 'sources',
  loading: false, saving: false, errors: [],
});

function messages(e: unknown): string[] {
  if (e instanceof ApiError) return e.messages;
  return [e instanceof Error ? e.message : String(e)];
}

class PipelinesStore extends StoreBase<PipelinesState> {
  /**
   * Bumped whenever the editor switches to another pipeline (open, new,
   * close, delete). A response that arrives after a switch belongs to the
   * old session and must not touch the editor.
   */
  private session = 0;

  constructor() {
    super(initial());
  }

  private nextSession(): number {
    return ++this.session;
  }

  async loadList(): Promise<void> {
    this.update(s => ({ ...s, listLoading: true, listError: '' }));
    try {
      const list = await pipelineRepository.list();
      this.update(s => ({ ...s, list, listLoading: false }));
    } catch (e) {
      this.update(s => ({ ...s, listLoading: false, listError: messages(e)[0] }));
    }
  }

  /** Open a saved pipeline for editing (by id or slug). */
  async open(ref: string, tab: EditorTab = 'sources'): Promise<void> {
    const session = this.nextSession();
    this.update(s => ({ ...s, openId: ref, saved: null, draft: null, loading: true, saving: false, errors: [], tab }));
    try {
      const saved = await pipelineRepository.get(ref);
      if (session !== this.session) return;
      this.update(s => ({ ...s, openId: saved.id, saved, draft: fromRecord(saved), loading: false }));
    } catch (e) {
      if (session !== this.session) return;
      this.update(s => ({ ...s, loading: false, errors: messages(e) }));
    }
  }

  /** Start a new, unsaved pipeline. */
  startNew(): void {
    this.nextSession();
    this.update(s => ({
      ...s, openId: null, saved: null, draft: emptyDraft(), tab: 'sources',
      loading: false, saving: false, errors: [],
    }));
  }

  close(): void {
    this.nextSession();
    this.update(s => ({
      ...s, openId: null, saved: null, draft: null, tab: 'sources', loading: false, saving: false, errors: [],
    }));
  }

  /** Apply one edit from ``draft.ts``. */
  edit(fn: (d: PipelineDraft) => PipelineDraft): void {
    this.update(s => (s.draft ? { ...s, draft: fn(s.draft) } : s));
  }

  setTab(tab: EditorTab): void {
    this.update(s => ({ ...s, tab }));
  }

  /** Create or update. Returns the saved pipeline, or null when there are errors to show. */
  async save(): Promise<PipelineRecord | null> {
    const { draft, saved } = this.getValue();
    if (!draft) return null;
    const { body, errors } = toBody(draft);
    if (!body) {
      this.update(s => ({ ...s, errors }));
      return null;
    }
    const session = this.session;
    this.update(s => ({ ...s, saving: true, errors: [] }));
    try {
      const result = saved
        ? await pipelineRepository.update(saved.id, body)
        : await pipelineRepository.create(body);
      this.update(s => {
        const list = [result, ...s.list.filter(p => p.id !== result.id)];
        // Another pipeline is open now: only the sidebar list learns about the save.
        if (session !== this.session) return { ...s, list };
        // Edits made while saving stay in the draft (and keep it dirty).
        const editedMeanwhile = s.draft !== draft;
        return {
          ...s, list, saving: false, openId: result.id, saved: result,
          draft: editedMeanwhile ? s.draft : fromRecord(result),
        };
      });
      return session === this.session ? result : null;
    } catch (e) {
      if (session === this.session) this.update(s => ({ ...s, saving: false, errors: messages(e) }));
      return null;
    }
  }

  /** Delete the open pipeline. */
  async remove(): Promise<boolean> {
    const { saved } = this.getValue();
    if (!saved) {
      this.close();
      return true;
    }
    const session = this.session;
    try {
      await pipelineRepository.remove(saved.id);
      const current = session === this.session;
      if (current) this.nextSession();
      this.update(s => {
        const list = s.list.filter(p => p.id !== saved.id);
        return current ? { ...initial(), list } : { ...s, list };
      });
      return current;
    } catch (e) {
      if (session === this.session) this.update(s => ({ ...s, errors: messages(e) }));
      return false;
    }
  }

  reset(): void {
    this.set(initial());
  }
}

export const pipelinesStore = new PipelinesStore();
