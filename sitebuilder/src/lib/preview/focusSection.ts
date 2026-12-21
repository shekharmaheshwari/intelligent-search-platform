// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Inside the preview iframe: outline one section, and optionally bring it into view. */
const ATTR = 'data-preview-focus';

/** Returns false when the section isn't on the page (yet), or is hidden. */
export function focusSection(id: string | null, scroll: boolean): boolean {
  document.querySelectorAll(`[${ATTR}]`).forEach(e => e.removeAttribute(ATTR));
  const el = id ? document.querySelector(`[data-section="${CSS.escape(id)}"]`) : null;
  if (!el) return false;
  el.setAttribute(ATTR, '');
  const box = el.firstElementChild;      // the wrapper itself has no box (display: contents)
  if (scroll && box) {
    const tall = box.getBoundingClientRect().height > window.innerHeight * 0.8;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    box.scrollIntoView({ block: tall ? 'start' : 'center', behavior: still ? 'auto' : 'smooth' });
  }
  return true;
}
