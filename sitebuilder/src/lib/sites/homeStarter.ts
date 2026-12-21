// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * "Home" starter: a new site with a Home page from the Home template, and the
 * site's shared header and footer. Add a search page and a default source later
 * (the header has no search box until then; product rails need a source).
 */
import { createSite, updateSite } from '../repository/sitesRepository.js';
import { createPage } from '../repository/pagesRepository.js';
import { defaultPageConfig, defaultTheme, type PageRecord } from '../types.js';
import { templateSections } from '../templates/pageTemplates.js';
import type { Section } from '../layout/schema.js';
import type { SiteConfig, SiteRecord } from './types.js';

const slugify = (v: string) => v.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 50) || 'site';

export function starterShared(name: string): Section[] {
  return [
    { id: 'header', role: 'header', type: 'header', region: 'top', visible: true, content: { logo_text: name },
      style: { variant: 'logo-left', settings: { search: 'none' } } },
    { id: 'footer', role: 'footer', type: 'footer', region: 'bottom', visible: true, content: { text: `© ${name}` },
      style: { variant: 'simple', settings: {} } },
  ];
}

/** The home page's sections: the Home template without shared types, and without the rail (it needs a source). */
export function starterHomeSections(): Section[] {
  return templateSections('home', true).filter(s => s.type !== 'product-rail');
}

export async function createHomeStarter(name: string): Promise<{ site: SiteRecord; home: PageRecord }> {
  const slug = slugify(name);
  const cfg: SiteConfig = { name, slug, accent_color: '#2f6b3a', theme: defaultTheme(), custom_css: null, theme_css: null,
                            shared: starterShared(name), home_page_id: '', search_page_id: '', default_source: null };
  const site = await createSite(cfg);
  const home = await createPage({
    ...defaultPageConfig(), kind: 'content', site_id: site.id, slug: `${slug}-home`, page_title: 'Home',
    index_id: '', pipeline_id: '', layout: { aside: 'hidden', sections: starterHomeSections() },
  });
  const linked = await updateSite(site.id, { ...site.config, home_page_id: home.id });
  return { site: linked, home };
}
