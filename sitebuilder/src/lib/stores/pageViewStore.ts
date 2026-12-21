// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Values derived from the published page's config and the search state that
 * several sections need (header and hero search boxes, filters, results,
 * drawer). SearchPage sets `pageConfig`; sections read `pageView`.
 */
import { derived, writable } from 'svelte/store';
import type { PageConfig, SortKey } from '../types.js';
import { effectiveCard, effectiveFeatures } from '../search/pageSource.js';
import { resolveLayout } from '../layout/legacy.js';
import {
  activeFilters, facets, imageSearchAvailable, priceAvailable, priceBands, shownFacets, sidebarColumn, tabs,
} from './searchStore.js';

export const SORTS: { key: SortKey; label: string }[] = [
  { key: 'relevance',  label: 'Relevance' },
  { key: 'price_asc',  label: 'Price: Low to High' },
  { key: 'price_desc', label: 'Price: High to Low' },
  { key: 'popularity', label: 'Popularity' },
];

/** The page being shown, with defaults filled (withDefaults). */
export const pageConfig = writable<PageConfig | null>(null);

export const pageView = derived(
  [pageConfig, priceAvailable, shownFacets, tabs, sidebarColumn, facets, imageSearchAvailable, activeFilters, priceBands],
  ([$cfg, $priceAvailable, $shownFacets, $tabs, $sidebarColumn, $facets, $imageSearch, $activeFilters, $priceBands]) => {
    if (!$cfg) return null;
    // Pipeline pages read cards from each source's mapping and drop one-index features.
    const feat = effectiveFeatures($cfg);
    const card = effectiveCard($cfg);
    // Price filter and price sorts need prices in the index (a website index has none).
    const showPrice = feat.price_filter && !!card.price_field && $priceAvailable;
    // The price field gets bands instead of raw value checkboxes.
    const facetFields = showPrice ? $shownFacets.filter(f => f !== card.price_field) : $shownFacets;
    const hasSidebar = facetFields.length > 0 || showPrice;
    // Pipeline pages use one layout for every tab: a sidebar column if any tab
    // has filters, none if no tab has — so switching tabs never shifts the results.
    const pipelineTabs = $tabs.length > 0;
    // The filters section's variant decides where sorting lives (top bar or results toolbar).
    const filters = resolveLayout($cfg).sections.find(s => s.type === 'filters' && s.visible);
    const filtersVariant = filters?.style.variant ?? 'sidebar';
    return {
      cfg:          $cfg,
      feat,
      card,
      accent:       $cfg.accent_color,
      perPage:      $cfg.grid.per_page ?? 12,
      showPrice,
      facetFields,
      pipelineTabs,
      showSidebar:  pipelineTabs ? $sidebarColumn : hasSidebar,
      anyFacetValues: showPrice || facetFields.some(f => ($facets[f] ?? []).length > 0),
      canImage:     feat.image_search && $imageSearch,
      sorts:        $priceAvailable ? SORTS : SORTS.filter(s => !s.key.startsWith('price_')),
      filtersVariant,
      sortInBar:    filtersVariant === 'top-bar' && filters?.style.settings.sort_in_bar === true,
      activeFilterCount: Object.values($activeFilters).reduce((s, v) => s + v.length, 0) + $priceBands.length,
    };
  },
);

export type PageView = NonNullable<import('svelte/store').StoresValues<typeof pageView>>;
