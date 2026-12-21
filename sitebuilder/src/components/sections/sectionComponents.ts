// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Section type → renderer. Types listed in lib/layout/rules.json without a
 * renderer here are valid in a saved layout but not drawn yet.
 * Adding a section: add its component and one line here. A variant that needs
 * different markup gets its own component in SECTION_VARIANTS ("type:variant");
 * other variants are styled by the type's component.
 */
import type { ComponentType } from 'svelte';
import type { SectionType } from '../../lib/layout/schema.js';
import AnnouncementSection from './AnnouncementSection.svelte';
import HeaderSection from './HeaderSection.svelte';
import HeroSection from './HeroSection.svelte';
import FiltersSection from './FiltersSection.svelte';
import ResultsSection from './ResultsSection.svelte';
import FooterSection from './FooterSection.svelte';
import AnnouncementRotating from './variants/AnnouncementRotating.svelte';
import HeroSplit from './variants/HeroSplit.svelte';
import FiltersTopBar from './variants/FiltersTopBar.svelte';
import FiltersDrawerButton from './variants/FiltersDrawerButton.svelte';
import FooterColumns from './variants/FooterColumns.svelte';
import InfoStripSection from './content/InfoStripSection.svelte';
import FeatureCardsSection from './content/FeatureCardsSection.svelte';
import LinkCardsSection from './content/LinkCardsSection.svelte';
import ImageTextSection from './content/ImageTextSection.svelte';
import EventListSection from './content/EventListSection.svelte';
import NewsletterSection from './content/NewsletterSection.svelte';
import BannerSection from './content/BannerSection.svelte';
import ContentSection from './content/ContentSection.svelte';
import SpacerSection from './content/SpacerSection.svelte';
import ColumnsSection from './content/ColumnsSection.svelte';
import ProductRailSection from './content/ProductRailSection.svelte';

export const SECTION_COMPONENTS: Partial<Record<SectionType, ComponentType>> = {
  announcement: AnnouncementSection,
  header:       HeaderSection,
  hero:         HeroSection,
  filters:      FiltersSection,
  results:      ResultsSection,
  footer:       FooterSection,
  'info-strip':    InfoStripSection,
  'feature-cards': FeatureCardsSection,
  'link-cards':    LinkCardsSection,
  'image-text':    ImageTextSection,
  'event-list':    EventListSection,
  newsletter:      NewsletterSection,
  banner:          BannerSection,
  content:         ContentSection,
  spacer:          SpacerSection,
  columns:         ColumnsSection,
  'product-rail':  ProductRailSection,
};

export const SECTION_VARIANTS: Record<string, ComponentType> = {
  'announcement:rotating': AnnouncementRotating,
  'hero:media-right':      HeroSplit,
  'hero:media-left':       HeroSplit,
  'filters:top-bar':       FiltersTopBar,
  'filters:drawer':        FiltersDrawerButton,
  'footer:columns':        FooterColumns,
};

/** Renderer for a section: its variant's component, else its type's. */
export function componentFor(type: SectionType, variant: string): ComponentType | undefined {
  return SECTION_VARIANTS[`${type}:${variant}`] ?? SECTION_COMPONENTS[type];
}
