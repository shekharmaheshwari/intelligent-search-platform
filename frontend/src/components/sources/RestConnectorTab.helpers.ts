// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

/** Form state for editing a saved REST connector on the Connector tab. */
import type { RestAuthConfig, RestConnectorConfig } from '../../lib/types';
import { restFieldsFrom } from './RebuildPanel.helpers';
import { parseKeyValueJson, validateAuth, withAuthDefaults } from './RestAuthFields.helpers';

export interface RestForm {
  url: string; method: string; headersRaw: string; body: string; auth: RestAuthConfig;
  result_path: string; id_field: string; title_field: string; content_field: string; url_field: string;
  pre_processor: string;
}

export function initRestForm(c: Record<string, unknown>): RestForm {
  const r = restFieldsFrom(c);
  return {
    url: r.url ?? '', method: r.method ?? 'GET', body: r.body ?? '',
    headersRaw: JSON.stringify(r.headers ?? {}, null, 2),
    auth: withAuthDefaults(r.auth),
    result_path:   String(c.result_path   ?? ''),
    id_field:      String(c.id_field      ?? 'id'),
    title_field:   String(c.title_field   ?? 'title'),
    content_field: String(c.content_field ?? 'content'),
    url_field:     String(c.url_field     ?? 'url'),
    pre_processor: r.pre_processor ?? '',
  };
}

/** '' when the form can be saved, else what to fix. */
export function validateRestForm(f: RestForm): string {
  if (!/^https?:\/\/\S+$/.test(f.url.trim())) return 'Enter an endpoint URL starting with http:// or https://';
  const headers = parseKeyValueJson(f.headersRaw);
  if (headers.error) return `Headers: ${headers.error}`;
  if (!f.id_field.trim()) return 'The ID field is needed to tell documents apart';
  return validateAuth(f.auth);
}

/** The config to save. Field renames (Mapping tab) aren't sent: the backend keeps the saved ones. */
export function buildRestConfig(f: RestForm): RestConnectorConfig {
  return {
    url: f.url.trim(), method: f.method, headers: parseKeyValueJson(f.headersRaw).value,
    body: f.body, auth: f.auth, result_path: f.result_path.trim(),
    id_field: f.id_field.trim(), title_field: f.title_field.trim(),
    content_field: f.content_field.trim(), url_field: f.url_field.trim(),
    pre_processor: f.pre_processor,
  };
}
