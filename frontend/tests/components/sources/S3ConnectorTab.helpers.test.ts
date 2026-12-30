// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import {
  initS3FromConnector, parseBucketInput, validateS3, buildS3Config,
} from '../../../src/components/sources/S3ConnectorTab.helpers';

describe('initS3FromConnector', () => {
  it('uses the backend defaults when nothing is saved', () => {
    expect(initS3FromConnector()).toEqual({
      bucket: '', prefix: '', region: '', endpointUrl: '',
      includePatterns: '', excludePatterns: '',
      maxObjects: 1000, readAll: false, maxObjectMb: 50, rootKey: '',
      idField: 'id', titleField: 'title', contentField: 'content', urlField: 'url',
      accessKeyId: '', secretAccessKey: '', sessionToken: '',
    });
  });

  it('never pre-fills credentials, even if a record somehow carried them', () => {
    const state = initS3FromConnector({
      bucket: 'b', access_key_id: 'AKIAEXAMPLE', secret_access_key: 's3cr3t', session_token: 'tok',
    });
    expect([state.accessKeyId, state.secretAccessKey, state.sessionToken]).toEqual(['', '', '']);
  });

  it('restores a saved connector, joining pattern arrays for editing', () => {
    const state = initS3FromConnector({
      type: 's3', bucket: 'b', prefix: 'p/', region: 'eu-west-1', endpoint_url: 'http://minio:9000',
      include_patterns: ['.json', '/2026/'], exclude_patterns: ['/archive/'],
      max_objects: 25, max_object_mb: 5, root_key: 'items',
      id_field: 'sku', title_field: 'name', content_field: 'desc', url_field: 'link',
    });
    expect(state.includePatterns).toBe('.json, /2026/');
    expect(state.excludePatterns).toBe('/archive/');
    expect(state.maxObjects).toBe(25);
    expect(state.idField).toBe('sku');
  });
});

describe('parseBucketInput', () => {
  it.each([
    ['my-bucket', { bucket: 'my-bucket' }],
    ['  my-bucket  ', { bucket: 'my-bucket' }],
    ['s3://my-bucket', { bucket: 'my-bucket' }],
    ['S3://my-bucket/', { bucket: 'my-bucket' }],
    ['s3://my-bucket/exports/products/', { bucket: 'my-bucket', prefix: 'exports/products/' }],
    ['my-bucket/exports', { bucket: 'my-bucket', prefix: 'exports' }],
    ['', { bucket: '' }],
  ])('%j → %j', (input, expected) => {
    expect(parseBucketInput(input)).toEqual(expected);
  });
});

describe('validateS3', () => {
  const ok = () => ({ ...initS3FromConnector(), bucket: 'b' });

  it('accepts a bucket with defaults', () => {
    expect(validateS3(ok())).toBe('');
  });

  it('requires a bucket, even when only the scheme was typed', () => {
    expect(validateS3({ ...ok(), bucket: '  ' })).toMatch(/Bucket name is required/);
    expect(validateS3({ ...ok(), bucket: 's3://' })).toMatch(/Bucket name is required/);
  });

  it('rejects limits the backend would reject', () => {
    expect(validateS3({ ...ok(), maxObjects: 0 })).toMatch(/Max objects/);
    expect(validateS3({ ...ok(), maxObjects: 100_001 })).toMatch(/Max objects/);
    expect(validateS3({ ...ok(), maxObjects: 1.5 })).toMatch(/Max objects/);
    expect(validateS3({ ...ok(), maxObjectMb: 2000 })).toMatch(/Max object size/);
    // A cleared number input binds null in Svelte.
    expect(validateS3({ ...ok(), maxObjects: null as unknown as number })).toMatch(/Max objects/);
  });

  it('ignores the max-objects limit when reading everything', () => {
    expect(validateS3({ ...ok(), readAll: true, maxObjects: null as unknown as number })).toBe('');
    expect(validateS3({ ...ok(), readAll: true, maxObjects: 0 })).toBe('');
    // The size limit still applies.
    expect(validateS3({ ...ok(), readAll: true, maxObjectMb: 0 })).toMatch(/Max object size/);
  });

  it('requires the access key and secret together', () => {
    expect(validateS3({ ...ok(), accessKeyId: 'AKIAEXAMPLE' })).toMatch(/both the access key ID and the secret/);
    expect(validateS3({ ...ok(), secretAccessKey: 's3cr3t' })).toMatch(/both the access key ID and the secret/);
    expect(validateS3({ ...ok(), sessionToken: 'tok' })).toMatch(/session token needs/);
    expect(validateS3({ ...ok(), accessKeyId: 'AKIAEXAMPLE', secretAccessKey: 's3cr3t' })).toBe('');
    expect(validateS3({ ...ok(), accessKeyId: 'ASIAEXAMPLE', secretAccessKey: 's3cr3t', sessionToken: 'tok' })).toBe('');
  });

  it('rejects an endpoint without a scheme', () => {
    expect(validateS3({ ...ok(), endpointUrl: 'localhost:9000' })).toMatch(/Endpoint URL/);
    expect(validateS3({ ...ok(), endpointUrl: 'http://localhost:9000' })).toBe('');
  });
});

describe('buildS3Config', () => {
  it('trims, splits patterns and falls back to default field names', () => {
    const cfg = buildS3Config({
      ...initS3FromConnector(),
      bucket: ' my-bucket ', prefix: ' exports/ ', region: ' us-east-1 ',
      includePatterns: ' .json , ,/2026/ ', excludePatterns: '',
      titleField: '  ', idField: 'sku',
    });
    expect(cfg).toEqual({
      type: 's3', bucket: 'my-bucket', prefix: 'exports/', region: 'us-east-1', endpoint_url: '',
      include_patterns: ['.json', '/2026/'], exclude_patterns: [],
      max_objects: 1000, read_all: false, max_object_mb: 50, root_key: '',
      id_field: 'sku', title_field: 'title', content_field: 'content', url_field: 'url',
    });
  });

  it('sends read_all, with a valid max_objects even if the disabled input was blanked', () => {
    const base = { ...initS3FromConnector(), bucket: 'b', readAll: true };
    expect(buildS3Config(base)).toMatchObject({ read_all: true, max_objects: 1000 });
    expect(buildS3Config({ ...base, maxObjects: 250 })).toMatchObject({ read_all: true, max_objects: 250 });
    expect(buildS3Config({ ...base, maxObjects: null as unknown as number }).max_objects).toBe(1000);
    expect(initS3FromConnector({ bucket: 'b', read_all: true }).readAll).toBe(true);
  });

  it('splits a pasted s3:// URI into bucket and prefix', () => {
    const cfg = buildS3Config({ ...initS3FromConnector(), bucket: 's3://my-bucket/exports/products/' });
    expect(cfg.bucket).toBe('my-bucket');
    expect(cfg.prefix).toBe('exports/products/');
  });

  it('lets an explicit prefix win over one in the pasted URI', () => {
    const cfg = buildS3Config({ ...initS3FromConnector(), bucket: 's3://my-bucket/old/', prefix: 'new/' });
    expect(cfg.prefix).toBe('new/');
  });

  const credentialKeys = (cfg: object) => Object.keys(cfg).filter(k => /key_id|secret|token/i.test(k));

  it('omits credential fields when none are entered', () => {
    expect(credentialKeys(buildS3Config({ ...initS3FromConnector(), bucket: 'b' }))).toEqual([]);
  });

  it('sends trimmed credentials when entered, and the token only if present', () => {
    const base = { ...initS3FromConnector(), bucket: 'b', accessKeyId: ' AKIAEXAMPLE ', secretAccessKey: ' s3cr3t ' };
    const longLived = buildS3Config(base);
    expect(longLived.access_key_id).toBe('AKIAEXAMPLE');
    expect(longLived.secret_access_key).toBe('s3cr3t');
    expect('session_token' in longLived).toBe(false);
    expect(buildS3Config({ ...base, sessionToken: ' tok ' }).session_token).toBe('tok');
  });

  it('drops credentials when asked to — saving the Connector tab runs nothing', () => {
    const state = { ...initS3FromConnector(), bucket: 'b', accessKeyId: 'AKIAEXAMPLE', secretAccessKey: 's3cr3t', sessionToken: 'tok' };
    expect(credentialKeys(buildS3Config(state, false))).toEqual([]);
  });

  it('round-trips through a saved connector', () => {
    const cfg = buildS3Config({ ...initS3FromConnector(), bucket: 'b', includePatterns: '.csv, .tsv', maxObjects: 7 });
    expect(buildS3Config(initS3FromConnector(cfg as unknown as Record<string, unknown>))).toEqual(cfg);
  });
});
