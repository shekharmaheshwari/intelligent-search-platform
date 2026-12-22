// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { get } from 'svelte/store';
import { render, fireEvent } from '@testing-library/svelte';
import { config, selectedId } from '../../src/lib/stores/builderStore';
import { builderView, device } from '../../src/lib/stores/previewStore';
import { defaultPageConfig } from '../../src/lib/types';
import { readMessage, searchKey } from '../../src/lib/preview/previewProtocol';
import { setPreviewMode } from '../../src/lib/preview/previewMode';
import { recordImpressions, recordClick } from '../../src/lib/controller/analyticsController';
import { getHistory, recordSearch } from '../../src/lib/services/actionHistoryService';
import PreviewPane from '../../src/components/builder/PreviewPane.svelte';
import ViewToggle from '../../src/components/builder/ViewToggle.svelte';
import { flush } from '../helpers';

vi.mock('../../src/lib/repository/analyticsRepository', () => ({ logImpressions: vi.fn(), logClick: vi.fn() }));
import { logImpressions, logClick } from '../../src/lib/repository/analyticsRepository';

const fromFrame = (frame: HTMLIFrameElement, data: unknown, origin = window.location.origin) =>
  window.dispatchEvent(new MessageEvent('message', { data, origin, source: frame.contentWindow }));

describe('builder preview', () => {
  beforeEach(() => {
    config.set({ ...defaultPageConfig(), index_id: 'idx1' });
    selectedId.set(null); device.set('desktop'); builderView.set('layout');
    setPreviewMode(false); localStorage.clear(); vi.clearAllMocks();
  });

  it('sends the unsaved config once the preview is ready, and selects the section clicked in it', async () => {
    const { container } = render(PreviewPane);
    const frame = container.querySelector('iframe')!;
    const posted = vi.spyOn(frame.contentWindow!, 'postMessage');

    fromFrame(frame, { type: 'isp-preview:ready' });
    expect(posted).toHaveBeenCalledWith({ type: 'isp-preview:config', config: get(config) }, window.location.origin);

    fromFrame(frame, { type: 'isp-preview:select', id: 'grid' });
    expect(get(selectedId)).toBe('grid');

    // Another origin, or a window that isn't the preview, is ignored.
    fromFrame(frame, { type: 'isp-preview:select', id: 'footer' }, 'https://evil.test');
    window.dispatchEvent(new MessageEvent('message', { data: { type: 'isp-preview:select', id: 'footer' }, origin: window.location.origin, source: window }));
    expect(get(selectedId)).toBe('grid');

    // Edits reach the preview shortly after they are made.
    config.update(c => ({ ...c, page_title: 'Edited' }));
    await new Promise(r => setTimeout(r, 200));
    expect(posted).toHaveBeenLastCalledWith(expect.objectContaining({ type: 'isp-preview:config', config: expect.objectContaining({ page_title: 'Edited' }) }), window.location.origin);
  });

  it('shows the chosen device width', async () => {
    const { container, getByRole } = render(PreviewPane);
    await fireEvent.click(getByRole('button', { name: /Mobile/ }));
    expect(get(device)).toBe('mobile');
    expect((container.querySelector('iframe') as HTMLIFrameElement).style.width).toBe('390px');
    await fireEvent.click(getByRole('button', { name: /Tablet/ }));
    expect((container.querySelector('iframe') as HTMLIFrameElement).style.width).toBe('768px');
  });

  it('offers Preview only once the page has something to search', async () => {
    const { getByRole, rerender } = render(ViewToggle, { props: { canPreview: false } });
    expect((getByRole('button', { name: 'Preview' }) as HTMLButtonElement).disabled).toBe(true);
    await rerender({ canPreview: true });
    await fireEvent.click(getByRole('button', { name: 'Preview' }));
    expect(get(builderView)).toBe('preview');
  });

  it('restarts the preview search only when a search setting changes', () => {
    const c = get(config);
    expect(searchKey({ ...c, page_title: 'Other', accent_color: '#000000' })).toBe(searchKey(c));
    expect(searchKey({ ...c, index_id: 'idx2' })).not.toBe(searchKey(c));
    expect(searchKey({ ...c, facets: ['brand'] })).not.toBe(searchKey(c));
  });

  it('accepts only its own messages', () => {
    const msg = (data: unknown, origin = window.location.origin, source: Window | null = window) =>
      readMessage(new MessageEvent('message', { data, origin, source }), window);
    expect(msg({ type: 'isp-preview:ready' })).toEqual({ type: 'isp-preview:ready' });
    expect(msg({ type: 'other' })).toBeNull();
    expect(msg({ type: 'isp-preview:ready' }, 'https://evil.test')).toBeNull();
  });

  it('keeps searches in the preview out of analytics and the shopper history', async () => {
    setPreviewMode(true);
    recordImpressions('idx1', 'kiwi', [{ doc_id: 'd1', rank: 1 }]);
    recordClick('idx1', 'kiwi', 'd1', 1);
    recordSearch('kiwi');
    await flush();
    expect(logImpressions).not.toHaveBeenCalled();
    expect(logClick).not.toHaveBeenCalled();
    expect(getHistory()).toEqual([]);

    setPreviewMode(false);
    recordImpressions('idx1', 'kiwi', [{ doc_id: 'd1', rank: 1 }]);
    expect(logImpressions).toHaveBeenCalledTimes(1);
  });
});
