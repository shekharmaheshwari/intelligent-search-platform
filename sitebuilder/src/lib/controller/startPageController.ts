// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A new page opened from "New page" (Pages or Sites): `/builder?start=<ref>&site=<id>&title=<name>`.
 * The page joins its site first, so the template leaves out the site's shared sections.
 */
import { get } from 'svelte/store';
import { config, patchConfig } from '../stores/builderStore.js';
import { loadSites, setPageSite } from './pageSiteController.js';
import { applySavedTemplate, applyTemplate, templateErrors } from './templateController.js';
import { openInBestView } from './builderViewController.js';
import { getTemplate } from '../repository/templatesRepository.js';
import { parseRef } from '../templates/templatePackage.js';
import type { TemplateId } from '../templates/pageTemplates.js';

const slugify = (v: string) => v.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 63);

export const isNewPageStart = (p: URLSearchParams) => p.has('start') || p.has('site') || p.has('title');

export async function startNewPage(params: URLSearchParams): Promise<void> {
  const title = params.get('title')?.trim();
  const siteId = params.get('site') ?? '';
  if (title) patchConfig({ page_title: title, slug: slugify(title) });
  if (siteId) { await loadSites().catch(() => undefined); setPageSite(siteId); }
  const ref = parseRef(params.get('start') ?? '');
  if (ref?.kind === 'builtin') applyTemplate(ref.id as TemplateId);
  if (ref?.kind === 'saved') {
    const rec = await getTemplate(ref.id).catch(() => null);
    if (rec) applySavedTemplate(rec);
    else templateErrors.set(['That template no longer exists.']);
  }
  openInBestView(get(config));
}
