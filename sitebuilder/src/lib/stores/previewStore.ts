// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** How the builder shows the page: the live preview (default once a source is chosen) or the layout of sections. */
import { writable } from 'svelte/store';

export type BuilderView = 'layout' | 'preview';
export type Device = 'desktop' | 'tablet' | 'mobile';

/** Width of the preview for each device, in CSS pixels (desktop: the whole preview area). */
export const DEVICE_WIDTH: Record<Device, number | null> = { desktop: null, tablet: 768, mobile: 390 };
export const DEVICE_LABEL: Record<Device, string> = { desktop: 'Desktop', tablet: 'Tablet', mobile: 'Mobile' };

export const builderView = writable<BuilderView>('layout');
export const device = writable<Device>('desktop');

/** Open the preview, e.g. once the page has an index or pipeline to search. */
export function showPreview(): void { builderView.set('preview'); }
