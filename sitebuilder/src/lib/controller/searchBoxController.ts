// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Search box behaviour shared by the header and hero sections: submit,
 * typeahead keyboard handling, suggestions and photo attach/drag/paste.
 */
import { get } from 'svelte/store';
import type { Suggestion } from '../types.js';
import {
  load, debouncedSuggest, cancelSuggest, navigateSugg, matchSuggestion, closeSugg, setImage,
} from './searchController.js';
import { activeSuggIdx, imageQuery, showSugg, suggestions } from '../stores/searchStore.js';
import { dragOver, imageError, preparingImage, queryText, searchDestination, suggFrom } from '../stores/searchBoxStore.js';
import { pageView } from '../stores/pageViewStore.js';
import { validateImageFile, fileToSearchDataUrl, imageFromTransfer } from '../helpers/imageUpload.js';

/** What the shopper actually typed — restored when arrowing back above the first suggestion. */
let typedQuery = '';

const canImage = () => !!get(pageView)?.canImage;

export function submit(pinnedHits?: string[]): void {
  cancelSuggest();
  // A page in a site without results sends the search to the site's search page.
  const dest = get(searchDestination);
  if (dest && window.location.pathname !== dest && !get(imageQuery)) {
    window.location.href = `${dest}?q=${encodeURIComponent(get(queryText).trim())}`;
    return;
  }
  load(get(queryText), 1, { pinnedHits });
}

/** Run a search for `text` as if the shopper typed it (hero chips, links). */
export function searchFor(text: string): void {
  closeSugg();
  queryText.set(text);
  submit();
}

export function onSearch(e: Event): void {
  e.preventDefault();
  const match = matchSuggestion(get(queryText));
  submit(match?.featured_doc_ids?.length ? match.featured_doc_ids : undefined);
}

export function onQueryInput(from: 'hero' | 'nav' = 'hero'): void {
  suggFrom.set(from);
  typedQuery = get(queryText);
  // With a photo attached, typed words refine the photo — no suggestions. Content pages have no index to suggest from.
  if (get(imageQuery) || get(pageView)?.cfg.kind === 'content') return;
  debouncedSuggest(typedQuery.trim());
}

export function pickSuggestion(s: Suggestion): void {
  closeSugg();
  if (s.mode === 'link' && s.url) { window.location.href = s.url; return; }
  queryText.set(s.text);
  submit(s.featured_doc_ids?.length ? s.featured_doc_ids : undefined);
}

export function onSearchKeydown(e: KeyboardEvent): void {
  if (!get(showSugg)) return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    const s = navigateSugg(e.key === 'ArrowDown' ? 1 : -1);
    queryText.set(s ? (s.mode === 'link' ? typedQuery : s.text) : typedQuery);
  } else if (e.key === 'Enter' && get(activeSuggIdx) >= 0) {
    e.preventDefault();
    pickSuggestion(get(suggestions)[get(activeSuggIdx)]);
  } else if (e.key === 'Escape') {
    e.preventDefault();               // a search input clears itself on Escape — just close the list
    queryText.set(typedQuery);
    closeSugg();
  }
}

export function clearSearch(): void {
  queryText.set('');
  submit();
}

export function closeSuggSoon(): void {
  setTimeout(() => closeSugg(), 150);
}

// ── Photo search ──────────────────────────────────────────────────────────
export async function attachImage(file: File | null | undefined, input?: HTMLInputElement): Promise<void> {
  if (!file || !canImage()) return;
  const problem = validateImageFile(file);
  if (problem) { imageError.set(problem); return; }
  imageError.set('');
  preparingImage.set(true);
  try {
    const dataUrl = await fileToSearchDataUrl(file);
    cancelSuggest();
    setImage({ dataUrl, name: file.name || 'Photo' }, get(queryText));
  } catch {
    imageError.set("We couldn't open that photo. Try another one.");
  } finally {
    preparingImage.set(false);
    if (input) input.value = '';          // allow picking the same file again
  }
}

export function removeImage(): void {
  imageError.set('');
  setImage(null, get(queryText));
}

export function onPaste(e: ClipboardEvent): void {
  const file = imageFromTransfer(e.clipboardData);
  if (file && canImage()) { e.preventDefault(); attachImage(file); }
}

export function onDragOver(e: DragEvent): void {
  if (!canImage() || !e.dataTransfer?.types.includes('Files')) return;
  e.preventDefault();
  dragOver.set(true);
}

export function onDragLeave(): void {
  dragOver.set(false);
}

export function onDrop(e: DragEvent): void {
  dragOver.set(false);
  const file = imageFromTransfer(e.dataTransfer);
  if (file && canImage()) { e.preventDefault(); attachImage(file); }
}
