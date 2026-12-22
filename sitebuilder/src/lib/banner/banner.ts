// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** A banner block: an image with text and an optional button, placed anywhere among the page's blocks. */

export type BannerLayout = 'image-right' | 'image-left' | 'background';
export type BannerStyle  = 'light' | 'accent' | 'dark';

export interface BannerContent {
  layout:       BannerLayout;
  style:        BannerStyle;
  title:        string;
  text:         string;
  image:        string;
  image_alt:    string;
  button_label: string;
  button_url:   string;
}

/** Matches the backend's MAX_BANNERS. */
export const MAX_BANNERS = 8;

export const defaultBanner = (): BannerContent => ({
  layout: 'image-right', style: 'light', title: 'Your headline', text: 'A line or two about it.',
  image: '', image_alt: '', button_label: '', button_url: '',
});

/** Web pages, paths on this site, anchors and email; anything else (e.g. javascript:) is dropped. */
const LINK_RE = /^(https?:\/\/\S+|\/\S*|#[\w-]*|mailto:\S+)$/;
export function safeLink(url: unknown): string {
  return typeof url === 'string' && LINK_RE.test(url.trim()) ? url.trim() : '';
}
