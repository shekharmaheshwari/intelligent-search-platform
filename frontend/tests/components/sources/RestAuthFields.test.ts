// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, fireEvent } from '@testing-library/svelte';
import type { IndexMeta } from '../../../src/lib/types';

const createIndex = vi.fn();
const ingestRest = vi.fn();
const rebuild = vi.fn();
const getStatus = vi.fn();
vi.mock('../../../src/lib/services/indexes/IndexService', () => ({
  indexService: {
    createIndex: (...a: unknown[]) => createIndex(...a),
    ingestRest: (...a: unknown[]) => ingestRest(...a),
    rebuild: (...a: unknown[]) => rebuild(...a),
    getStatus: (...a: unknown[]) => getStatus(...a),
    setIndexEmbedModel: vi.fn(),
  },
}));
vi.mock('../../../src/lib/services/extensions/ExtensionService', () => ({
  extensionService: { listExtensions: vi.fn(async () => []), assignExtension: vi.fn() },
}));
vi.mock('../../../src/lib/services/settings/SettingsService', () => ({
  settingsService: { getSettings: vi.fn(async () => ({ embedModel: 'm', availableModels: [] })) },
}));

import RestAuthFields from '../../../src/components/sources/RestAuthFields.svelte';
import RebuildPanel from '../../../src/components/sources/RebuildPanel.svelte';
import CreateWizard from '../../../src/components/sources/CreateWizard.svelte';
import RestConnectorTab from '../../../src/components/sources/RestConnectorTab.svelte';

const flush = () => new Promise(r => setTimeout(r, 0));

function indexWith(connector: Record<string, unknown>): IndexMeta {
  return { id: 'idx1', name: 'Phones', connectors: [connector] } as unknown as IndexMeta;
}

async function openAdvanced(getByText: (t: string | RegExp) => HTMLElement) {
  await fireEvent.click(getByText(/Advanced token settings/));
}

async function typeInto(el: HTMLElement, value: string) {
  await fireEvent.input(el, { target: { value } });
}

beforeEach(() => {
  vi.clearAllMocks();
  rebuild.mockResolvedValue({ state: 'queued' });
  getStatus.mockResolvedValue({ state: 'running' });
  createIndex.mockResolvedValue({ id: 'idx1' });
});

describe('RestAuthFields', () => {
  it('starts on None and shows only the fields for the chosen type', async () => {
    const { getByText, queryByText, queryByPlaceholderText, getByPlaceholderText } = render(RestAuthFields);
    expect(getByText('None').classList.contains('sel')).toBe(true);
    expect(queryByPlaceholderText('your-api-key')).toBeNull();

    await fireEvent.click(getByText('API key'));
    expect(getByPlaceholderText('your-api-key')).toBeTruthy();
    expect(queryByText(/Token URL/)).toBeNull();

    await fireEvent.click(getByText('OAuth 2.0'));
    expect(getByPlaceholderText('https://auth.example.com/oauth/token')).toBeTruthy();
    expect(queryByPlaceholderText('your-api-key')).toBeNull();
  });

  it('shows username/password only for the password grant and refresh token only for that grant', async () => {
    const { getByText, getByLabelText, queryByLabelText } = render(RestAuthFields, { auth: { type: 'oauth2' } });
    expect(queryByLabelText('Username')).toBeNull();
    await fireEvent.change(getByLabelText('Grant type'), { target: { value: 'password' } });
    expect(getByLabelText('Username')).toBeTruthy();
    expect(getByLabelText('Password')).toBeTruthy();
    await fireEvent.change(getByLabelText('Grant type'), { target: { value: 'refresh_token' } });
    expect(queryByLabelText('Username')).toBeNull();
    expect(getByText('Refresh token', { selector: 'label' })).toBeTruthy();
  });

  it('shows an error for invalid advanced JSON', async () => {
    const { getByText, getByPlaceholderText, findByText } = render(RestAuthFields, { auth: { type: 'oauth2' } });
    await openAdvanced(getByText);
    await typeInto(getByPlaceholderText('{"resource": "products"}'), '{bad');
    expect(await findByText('Extra token fields: invalid JSON')).toBeTruthy();
  });

  it('opens the advanced section by default when saved settings use it', () => {
    const { getByPlaceholderText } = render(RestAuthFields, { auth: { type: 'oauth2', token_field: 'data.jwt' } });
    expect((getByPlaceholderText('access_token') as HTMLInputElement).value).toBe('data.jwt');
  });
});

describe('RebuildPanel authentication', () => {
  const oauth = { type: 'rest', url: 'https://api.example.com/p',
                  auth: { type: 'oauth2', token_url: 'https://auth.example.com/token', client_id: 'cid' } };

  it('pre-fills saved auth and sends it with the rebuild', async () => {
    const { getByText, getByPlaceholderText } = render(RebuildPanel, { index: indexWith(oauth) });
    expect((getByPlaceholderText('https://auth.example.com/oauth/token') as HTMLInputElement).value)
      .toBe('https://auth.example.com/token');
    await fireEvent.click(getByText(/Run Rebuild/));
    expect(rebuild).toHaveBeenCalledTimes(1);
    const cfg = rebuild.mock.calls[0][1];
    expect(cfg.auth).toMatchObject({ type: 'oauth2', token_url: 'https://auth.example.com/token', client_id: 'cid' });
  });

  it('blocks the rebuild while advanced JSON is invalid', async () => {
    const { getByText, getByPlaceholderText, findAllByText } = render(RebuildPanel, { index: indexWith(oauth) });
    await openAdvanced(getByText);
    await typeInto(getByPlaceholderText('{"X-Tenant": "acme"}'), 'not json');
    await fireEvent.click(getByText(/Run Rebuild/));
    expect(rebuild).not.toHaveBeenCalled();
    expect((await findAllByText(/Token request headers: invalid JSON/)).length).toBeGreaterThan(0);
  });

  it('sends parsed advanced JSON once it is valid', async () => {
    const { getByText, getByPlaceholderText } = render(RebuildPanel, { index: indexWith(oauth) });
    await openAdvanced(getByText);
    await typeInto(getByPlaceholderText('{"resource": "products"}'), '{"resource": "products"}');
    await fireEvent.click(getByText(/Run Rebuild/));
    expect(rebuild.mock.calls[0][1].auth.extra_params).toEqual({ resource: 'products' });
  });

  it('blocks the rebuild when OAuth 2.0 has no token URL', async () => {
    const { getByText, findAllByText } = render(RebuildPanel, {
      index: indexWith({ ...oauth, auth: { type: 'oauth2' } }) });
    await fireEvent.click(getByText(/Run Rebuild/));
    expect(rebuild).not.toHaveBeenCalled();
    expect((await findAllByText('OAuth 2.0 needs a token URL')).length).toBeGreaterThan(0);
  });

  it('blocks the rebuild when the API key value is empty', async () => {
    const { getByText, findAllByText } = render(RebuildPanel, {
      index: indexWith({ ...oauth, auth: { type: 'api_key', key_name: 'X-API-Key', key_value: '' } }) });
    await fireEvent.click(getByText(/Run Rebuild/));
    expect(rebuild).not.toHaveBeenCalled();
    expect((await findAllByText('API key needs a key name and a key value')).length).toBeGreaterThan(0);
  });
});

describe('CreateWizard authentication', () => {
  async function toConnectorStep() {
    const r = render(CreateWizard);
    await typeInto(r.getByPlaceholderText('My Knowledge Base'), 'Phones');
    await fireEvent.click(r.getByText('Next →'));
    await flush();
    await typeInto(r.getByPlaceholderText('https://api.example.com/data'), 'https://api.example.com/p');
    return r;
  }

  it('blocks Next while advanced JSON is invalid, then allows it once fixed', async () => {
    const r = await toConnectorStep();
    await fireEvent.click(r.getByText('OAuth 2.0'));
    await typeInto(r.getByPlaceholderText('https://auth.example.com/oauth/token'), 'https://auth.example.com/token');
    await openAdvanced(r.getByText);
    const extra = r.getByPlaceholderText('{"resource": "products"}');
    await typeInto(extra, '{bad');
    await fireEvent.click(r.getByText('Next: Field Mapping →'));
    expect(r.getAllByText('Extra token fields: invalid JSON').length).toBeGreaterThan(0);
    expect(r.queryByText('Next: Field Mapping →')).toBeTruthy();      // still on step 2

    await typeInto(extra, '{"resource": "products"}');
    await fireEvent.click(r.getByText('Next: Field Mapping →'));
    expect(r.queryByText('Next: Field Mapping →')).toBeNull();        // moved on
  });

  it('blocks Next when OAuth 2.0 has no token URL', async () => {
    const r = await toConnectorStep();
    await fireEvent.click(r.getByText('OAuth 2.0'));
    await fireEvent.click(r.getByText('Next: Field Mapping →'));
    expect(r.getByText('OAuth 2.0 needs a token URL')).toBeTruthy();
  });

  it('ignores invalid advanced JSON after switching away from OAuth 2.0', async () => {
    const r = await toConnectorStep();
    await fireEvent.click(r.getByText('OAuth 2.0'));
    await typeInto(r.getByPlaceholderText('https://auth.example.com/oauth/token'), 'https://auth.example.com/token');
    await openAdvanced(r.getByText);
    await typeInto(r.getByPlaceholderText('{"resource": "products"}'), '{bad');
    await fireEvent.click(r.getByText('None'));
    await fireEvent.click(r.getByText('Next: Field Mapping →'));
    expect(r.queryByText('Next: Field Mapping →')).toBeNull();
  });
});

describe('RestConnectorTab authentication summary', () => {
  it.each([
    [undefined, 'None'],
    [{ type: 'none' }, 'None'],
    [{ type: 'api_key', key_in: 'header' }, 'API key (header)'],
    [{ type: 'api_key', key_in: 'query' }, 'API key (query parameter)'],
    [{ type: 'oauth2', grant_type: 'client_credentials' }, 'OAuth 2.0 — client credentials'],
    [{ type: 'oauth2', grant_type: 'refresh_token' }, 'OAuth 2.0 — refresh token'],
  ])('shows %j as "%s"', (auth, label) => {
    const { getByText } = render(RestConnectorTab, { connector: { url: 'https://x', ...(auth ? { auth } : {}) } });
    expect(getByText(label)).toBeTruthy();
  });

  it('shows the token URL for OAuth 2.0 and never the secret', () => {
    const { getByText, container } = render(RestConnectorTab, { connector: { url: 'https://x',
      auth: { type: 'oauth2', token_url: 'https://auth.example.com/token', client_secret: 's3cret' } } });
    expect(getByText('https://auth.example.com/token')).toBeTruthy();
    expect(container.textContent).not.toContain('s3cret');
  });
});
