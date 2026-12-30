// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import type { S3ConnectorConfig } from '../../lib/types';

/** Backend limits — keep in sync with S3ConnectorConfig in backend/src/isp/models/index.py. */
export const S3_MAX_OBJECTS_LIMIT = 100_000;
export const S3_MAX_OBJECT_MB_LIMIT = 1024;

/** File extensions the backend connector parses; anything else in the bucket is skipped. */
export const S3_SUPPORTED_TYPES = '.json, .jsonl, .ndjson, .csv, .tsv, .txt, .md, .html, .pdf, .docx';

/**
 * Form state for the S3 connector, shared by the create wizard, the rebuild panel
 * and the Connector tab. Patterns are edited as one comma-separated string.
 *
 * The three credential fields are per-run: they are never read back from a saved
 * connector (the backend does not store them) and always start blank.
 */
export interface S3State {
  bucket:          string;
  prefix:          string;
  region:          string;
  endpointUrl:     string;
  includePatterns: string;
  excludePatterns: string;
  maxObjects:      number;
  readAll:         boolean;
  maxObjectMb:     number;
  rootKey:         string;
  idField:         string;
  titleField:      string;
  contentField:    string;
  urlField:        string;
  accessKeyId:     string;
  secretAccessKey: string;
  sessionToken:    string;
}

function joinPatterns(v: unknown): string {
  return Array.isArray(v) ? v.map(String).join(', ') : '';
}

function splitPatterns(v: string): string[] {
  return v.split(',').map(p => p.trim()).filter(Boolean);
}

/** Build form state from a saved connector record; missing fields get the backend defaults. */
export function initS3FromConnector(connector: Record<string, unknown> = {}): S3State {
  return {
    bucket:          String(connector.bucket        ?? ''),
    prefix:          String(connector.prefix        ?? ''),
    region:          String(connector.region        ?? ''),
    endpointUrl:     String(connector.endpoint_url  ?? ''),
    includePatterns: joinPatterns(connector.include_patterns),
    excludePatterns: joinPatterns(connector.exclude_patterns),
    maxObjects:      Number(connector.max_objects   ?? 1000),
    readAll:         Boolean(connector.read_all     ?? false),
    maxObjectMb:     Number(connector.max_object_mb ?? 50),
    rootKey:         String(connector.root_key      ?? ''),
    idField:         String(connector.id_field      ?? 'id'),
    titleField:      String(connector.title_field   ?? 'title'),
    contentField:    String(connector.content_field ?? 'content'),
    urlField:        String(connector.url_field     ?? 'url'),
    // Deliberately not read from ``connector`` — credentials are never persisted.
    accessKeyId:     '',
    secretAccessKey: '',
    sessionToken:    '',
  };
}

/**
 * Accept what people actually paste: a bare bucket name, an ``s3://bucket/prefix``
 * URI, or a bucket name with a trailing slash. Returns the bucket and, when the
 * input carried one, the prefix.
 */
export function parseBucketInput(raw: string): { bucket: string; prefix?: string } {
  const trimmed = raw.trim().replace(/^s3:\/\//i, '');
  const slash = trimmed.indexOf('/');
  if (slash === -1) return { bucket: trimmed };
  const prefix = trimmed.slice(slash + 1);
  return prefix ? { bucket: trimmed.slice(0, slash), prefix } : { bucket: trimmed.slice(0, slash) };
}

/** Return a user-facing error message, or '' when the state can be submitted. */
export function validateS3(state: S3State): string {
  const { bucket } = parseBucketInput(state.bucket);
  if (!bucket) return 'Bucket name is required';
  // Max objects is ignored (and its input disabled) when reading everything.
  if (!state.readAll && (!Number.isInteger(state.maxObjects) || state.maxObjects < 1 || state.maxObjects > S3_MAX_OBJECTS_LIMIT)) {
    return `Max objects must be a whole number between 1 and ${S3_MAX_OBJECTS_LIMIT.toLocaleString('en-US')}`;
  }
  if (!Number.isInteger(state.maxObjectMb) || state.maxObjectMb < 1 || state.maxObjectMb > S3_MAX_OBJECT_MB_LIMIT) {
    return `Max object size must be a whole number between 1 and ${S3_MAX_OBJECT_MB_LIMIT} MB`;
  }
  const hasKey = Boolean(state.accessKeyId.trim());
  const hasSecret = Boolean(state.secretAccessKey.trim());
  if (hasKey !== hasSecret) return 'Enter both the access key ID and the secret access key, or leave both blank';
  if (state.sessionToken.trim() && !hasKey) return 'A session token needs an access key ID and secret access key';
  const endpoint = state.endpointUrl.trim();
  if (endpoint && !/^https?:\/\//i.test(endpoint)) return 'Endpoint URL must start with http:// or https://';
  return '';
}

/**
 * Convert form state to the request body. Blank field shortcuts fall back to the defaults.
 * Credentials are included only when entered and only when ``withCredentials`` is true —
 * pass false where nothing is run (saving the Connector tab), so keys are never sent needlessly.
 */
export function buildS3Config(state: S3State, withCredentials = true): S3ConnectorConfig {
  const parsed = parseBucketInput(state.bucket);
  const accessKeyId = state.accessKeyId.trim();
  const secretAccessKey = state.secretAccessKey.trim();
  const sessionToken = state.sessionToken.trim();
  const credentials = withCredentials && accessKeyId && secretAccessKey
    ? {
        access_key_id: accessKeyId,
        secret_access_key: secretAccessKey,
        ...(sessionToken && { session_token: sessionToken }),
      }
    : {};
  return {
    type:             's3',
    bucket:           parsed.bucket,
    // An explicit prefix field wins over one pasted as part of an s3:// URI.
    prefix:           state.prefix.trim() || parsed.prefix || '',
    region:           state.region.trim(),
    endpoint_url:     state.endpointUrl.trim(),
    include_patterns: splitPatterns(state.includePatterns),
    exclude_patterns: splitPatterns(state.excludePatterns),
    // With read_all the cap is unused, but the backend still validates it — send
    // a valid value even if the disabled input was left blank or out of range.
    max_objects:      state.readAll && !(Number.isInteger(state.maxObjects) && state.maxObjects >= 1 && state.maxObjects <= S3_MAX_OBJECTS_LIMIT)
      ? 1000 : state.maxObjects,
    read_all:         state.readAll,
    max_object_mb:    state.maxObjectMb,
    root_key:         state.rootKey.trim(),
    id_field:         state.idField.trim()      || 'id',
    title_field:      state.titleField.trim()   || 'title',
    content_field:    state.contentField.trim() || 'content',
    url_field:        state.urlField.trim()     || 'url',
    ...credentials,
  };
}
