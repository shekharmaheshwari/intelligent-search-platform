// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, fireEvent } from '@testing-library/svelte';
import type { IndexMeta } from '../../../src/lib/types';

const createIndex = vi.fn();
const ingestRest = vi.fn();
const rebuild = vi.fn();
const getStatus = vi.fn();
const saveRestConnector = vi.fn();
const deleteIndex = vi.fn(async (..._a: unknown[]) => {});
const discardIndex = vi.fn(async (..._a: unknown[]) => {});
vi.mock('../../../src/lib/services/indexes/IndexService', () => ({
  indexService: {
    createIndex: (...a: unknown[]) => createIndex(...a),
    ingestRest: (...a: unknown[]) => ingestRest(...a),
    rebuild: (...a: unknown[]) => rebuild(...a),
    getStatus: (...a: unknown[]) => getStatus(...a),
    saveRestConnector: (...a: unknown[]) => saveRestConnector(...a),
    deleteIndex: (...a: unknown[]) => deleteIndex(...a),
    discardIndex: (...a: unknown[]) => discardIndex(...a),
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

describe('CreateWizard saving', () => {
  it('saves nothing until the wizard is finished, so leaving early leaves no index', async () => {
    const r = render(CreateWizard);
    await typeInto(r.getByPlaceholderText('My Knowledge Base'), 'Phones');
    await fireEvent.click(r.getByText('Next →'));
    await flush();
    expect(r.getByPlaceholderText('https://api.example.com/data')).toBeTruthy();   // on step 2
    r.unmount();
    expect(createIndex).not.toHaveBeenCalled();
    expect(deleteIndex).not.toHaveBeenCalled();
  });

  async function toLastStep() {
    const r = render(CreateWizard);
    await typeInto(r.getByPlaceholderText('My Knowledge Base'), 'Phones');
    await fireEvent.click(r.getByText('Next →'));
    await flush();
    await typeInto(r.getByPlaceholderText('https://api.example.com/data'), 'https://api.example.com/p');
    await fireEvent.click(r.getByText('Next: Field Mapping →'));
    await fireEvent.click(r.getByText('Next: Extensions →'));
    await flush();
    await fireEvent.click(r.getByText('Next: Embedding Model →'));
    await flush();
    return r;
  }

  it('discards (never deletes) an index whose ingest failed when the wizard is closed', async () => {
    ingestRest.mockRejectedValueOnce(new Error('boom'));
    const r = await toLastStep();
    await fireEvent.click(r.getByText('Start Ingestion →'));
    await flush();
    expect(createIndex).toHaveBeenCalledOnce();
    r.unmount();
    expect(discardIndex).toHaveBeenCalledWith('idx1');
    expect(deleteIndex).not.toHaveBeenCalled();
  });

  it('closing during setup discards once setup settles, and keeps an index whose ingest started', async () => {
    let finish!: () => void;
    ingestRest.mockReturnValueOnce(new Promise<void>((res) => { finish = res; }));
    const r = await toLastStep();
    await fireEvent.click(r.getByText('Start Ingestion →'));
    await flush();
    expect(r.getByText('Starting…')).toBeTruthy();
    r.unmount();                                   // closed while ingest request is in flight
    finish();
    await flush();
    expect(discardIndex).not.toHaveBeenCalled();   // ingest started, so the index is kept
    expect(deleteIndex).not.toHaveBeenCalled();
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

describe('RestConnectorTab editing', () => {
  const saved = { type: 'rest', url: 'https://api.test/products', method: 'POST', headers: { 'X-Site': 'us' },
    body: '{"page":1}', result_path: 'data.items', id_field: 'sku', title_field: 'name',
    auth: { type: 'api_key', key_name: 'X-Key', key_value: 'k1', key_in: 'header' }, field_map: { name: 'title' } };

  beforeEach(() => saveRestConnector.mockReset());

  it('opens with the saved request, auth and field names filled in', () => {
    const { container, getByDisplayValue } = render(RestConnectorTab, { indexId: 'idx1', connector: saved });
    expect(getByDisplayValue('https://api.test/products')).toBeTruthy();
    expect((container.querySelector('select') as HTMLSelectElement).value).toBe('POST');
    expect(getByDisplayValue('data.items')).toBeTruthy();
    expect(getByDisplayValue('sku')).toBeTruthy();
    expect(container.textContent).toContain('edit on the Mapping tab');
    expect(container.textContent).not.toContain('k1');            // secrets only in inputs, never as text
  });

  it('saves the edited connector without fetching, and without the Mapping tab renames', async () => {
    saveRestConnector.mockResolvedValue({ connectors: [{ ...saved, url: 'https://api.test/v2' }] });
    const { getByDisplayValue, getByText, component } = render(RestConnectorTab, { indexId: 'idx1', connector: saved });
    const savedEvents: Record<string, unknown>[][] = [];
    component.$on('saved', (e: CustomEvent) => savedEvents.push(e.detail));
    await typeInto(getByDisplayValue('https://api.test/products'), 'https://api.test/v2');
    await fireEvent.click(getByText('Save connector'));
    await flush();
    expect(saveRestConnector).toHaveBeenCalledOnce();
    const [id, cfg] = saveRestConnector.mock.calls[0];
    expect(id).toBe('idx1');
    expect(cfg).toMatchObject({ url: 'https://api.test/v2', method: 'POST', headers: { 'X-Site': 'us' },
      result_path: 'data.items', id_field: 'sku', auth: { type: 'api_key', key_value: 'k1' } });
    expect(cfg).not.toHaveProperty('field_map');
    expect(ingestRest).not.toHaveBeenCalled();
    expect(savedEvents[0]?.[0]).toMatchObject({ url: 'https://api.test/v2' });   // parent gets the new config
    expect(rebuild).not.toHaveBeenCalled();
    expect(getByText('✓ Saved')).toBeTruthy();
  });

  it.each([
    ['url', 'not a url', 'endpoint URL'],
    ['headers', '{ bad', 'Headers'],
  ])('refuses to save a bad %s', async (what, value, message) => {
    const { getByDisplayValue, getByText, container } = render(RestConnectorTab, { indexId: 'idx1', connector: saved });
    const el = what === 'url' ? getByDisplayValue('https://api.test/products')
      : getByDisplayValue(/"X-Site"/);
    await typeInto(el, value);
    await fireEvent.click(getByText('Save connector'));
    expect(saveRestConnector).not.toHaveBeenCalled();
    expect(container.querySelector('.err')?.textContent).toContain(message);
  });
});
