// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * How the website connector finds pages: from a sitemap, by following links
 * from a start ("parent") URL, or just one page. Backend: services/infra/web_discovery.py.
 */

export type DiscoveryMode = 'sitemap' | 'links' | 'single';

export const DEFAULT_MAX_DEPTH = 5;

export interface DiscoveryOption {
  mode:        DiscoveryMode;
  label:       string;
  urlLabel:    string;
  placeholder: string;
  help:        string;
}

export const DISCOVERY_OPTIONS: DiscoveryOption[] = [
  {
    mode: 'sitemap', label: 'Sitemap',
    urlLabel: 'Sitemap URL', placeholder: 'https://example.com/sitemap.xml',
    help: 'Index the pages listed in the site\'s sitemap.',
  },
  {
    mode: 'links', label: 'Website (follow links)',
    urlLabel: 'Start URL', placeholder: 'https://example.com/docs/',
    help: 'Start at this page and follow its links on the same site, staying under this URL\'s path. '
        + 'https://example.com/docs/ indexes every page under /docs/; https://example.com/ indexes the whole site.',
  },
  {
    mode: 'single', label: 'Single page',
    urlLabel: 'Page URL', placeholder: 'https://example.com/about',
    help: 'Index just this one page.',
  },
];

export function discoveryOption(mode: DiscoveryMode): DiscoveryOption {
  return DISCOVERY_OPTIONS.find(o => o.mode === mode) ?? DISCOVERY_OPTIONS[0];
}

/** Discovery settings saved on a connector (older connectors have none: sitemap). */
export function initDiscovery(connector: Record<string, unknown>): { discovery: DiscoveryMode; maxDepth: number } {
  const mode = connector.discovery as DiscoveryMode;
  return {
    discovery: DISCOVERY_OPTIONS.some(o => o.mode === mode) ? mode : 'sitemap',
    maxDepth:  Number(connector.max_depth ?? DEFAULT_MAX_DEPTH),
  };
}

/** Connector fields for the chosen discovery mode. */
export function discoveryConfig(discovery: DiscoveryMode, maxDepth: number): { discovery: DiscoveryMode; max_depth?: number } {
  return discovery === 'links' ? { discovery, max_depth: maxDepth } : { discovery };
}

/** Error message for the URL field, or '' when it is fine. */
export function validateDiscoveryUrl(discovery: DiscoveryMode, url: string): string {
  const value = url.trim();
  if (!value) return `${discoveryOption(discovery).urlLabel} is required`;
  if (!/^https?:\/\/[^/\s]+/i.test(value)) return 'Enter a full URL starting with http:// or https://';
  return '';
}

/** Badge for a website connector in the sources list: "sitemap", or "website" / "page" for the other modes. */
export function websiteBadge(connector: Record<string, unknown>): string {
  const { discovery } = initDiscovery(connector);
  return discovery === 'links' ? 'website' : discovery === 'single' ? 'page' : 'sitemap';
}
