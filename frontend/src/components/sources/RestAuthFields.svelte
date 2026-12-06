<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<!--
  Authentication settings for a REST connector.
  - None: only the static headers are sent.
  - API key: sent as a header or a query parameter.
  - OAuth 2.0: the backend calls the token URL first, then sends the token on the data call.
  Bind ``auth``; it always holds a complete RestAuthConfig.
  Bind ``error``: non-empty while a JSON box is invalid — parents must block submit.
-->
<script lang="ts">
  import type { RestAuthConfig } from '../../lib/types';
  import { withAuthDefaults, parseKeyValueJson } from './RestAuthFields.helpers';

  export let auth: RestAuthConfig = withAuthDefaults();
  export let disabled = false;
  /** Non-empty while the advanced JSON boxes are invalid; ``auth`` is not usable then. */
  export let error = '';

  auth = withAuthDefaults(auth);

  // JSON text boxes for the two map fields; parsed back into ``auth`` on change.
  let extraParamsRaw  = Object.keys(auth.extra_params ?? {}).length ? JSON.stringify(auth.extra_params, null, 2) : '';
  let tokenHeadersRaw = Object.keys(auth.token_headers ?? {}).length ? JSON.stringify(auth.token_headers, null, 2) : '';
  let mapError = '';
  let showAdvanced = Boolean(extraParamsRaw || tokenHeadersRaw)
    || auth.token_field !== 'access_token' || auth.body_format !== 'form'
    || auth.header_name !== 'Authorization' || auth.token_prefix !== 'Bearer';

  $: {
    const p = parseKeyValueJson(extraParamsRaw);
    const h = parseKeyValueJson(tokenHeadersRaw);
    mapError = p.error ? `Extra token fields: ${p.error}` : h.error ? `Token request headers: ${h.error}` : '';
    // Only OAuth 2.0 sends these; an invalid box on another auth type is ignored.
    error = auth.type === 'oauth2' ? mapError : '';
    if (!p.error) auth.extra_params = p.value;
    if (!h.error) auth.token_headers = h.value;
  }
</script>

<fieldset class="auth" {disabled}>
  <legend>Authentication</legend>

  <div class="seg" role="radiogroup" aria-label="Authentication type">
    <button type="button" class:sel={auth.type === 'none'}    on:click={() => auth.type = 'none'}>None</button>
    <button type="button" class:sel={auth.type === 'api_key'} on:click={() => auth.type = 'api_key'}>API key</button>
    <button type="button" class:sel={auth.type === 'oauth2'}  on:click={() => auth.type = 'oauth2'}>OAuth 2.0</button>
  </div>

  {#if auth.type === 'none'}
    <p class="hint">No extra authentication. Static headers above are still sent.</p>

  {:else if auth.type === 'api_key'}
    <div class="row">
      <label>Key name
        <input bind:value={auth.key_name} placeholder="X-API-Key" />
      </label>
      <label class="narrow">Send in
        <select bind:value={auth.key_in}>
          <option value="header">Header</option>
          <option value="query">Query parameter</option>
        </select>
      </label>
    </div>
    <label>Key value
      <input type="password" bind:value={auth.key_value} autocomplete="off" placeholder="your-api-key" />
    </label>

  {:else}
    <p class="hint">Before each fetch, ISP calls the token URL, then sends the token on the data request. Tokens are reused until they expire.</p>
    <label>Token URL <span class="req">*</span>
      <input bind:value={auth.token_url} placeholder="https://auth.example.com/oauth/token" />
    </label>
    <div class="row">
      <label>Grant type
        <select bind:value={auth.grant_type}>
          <option value="client_credentials">Client credentials</option>
          <option value="password">Password</option>
          <option value="refresh_token">Refresh token</option>
        </select>
      </label>
      <label>Send client credentials
        <select bind:value={auth.client_auth}>
          <option value="body">In request body</option>
          <option value="basic">As Basic auth header</option>
        </select>
      </label>
    </div>
    <div class="row">
      <label>Client ID
        <input bind:value={auth.client_id} autocomplete="off" />
      </label>
      <label>Client secret
        <input type="password" bind:value={auth.client_secret} autocomplete="off" />
      </label>
    </div>
    {#if auth.grant_type === 'password'}
      <div class="row">
        <label>Username
          <input bind:value={auth.username} autocomplete="off" />
        </label>
        <label>Password
          <input type="password" bind:value={auth.password} autocomplete="off" />
        </label>
      </div>
    {:else if auth.grant_type === 'refresh_token'}
      <label>Refresh token
        <input type="password" bind:value={auth.refresh_token} autocomplete="off" />
      </label>
    {/if}
    <div class="row">
      <label>Scope <span class="hint-inline">(optional)</span>
        <input bind:value={auth.scope} placeholder="read:products" />
      </label>
      <label>Audience <span class="hint-inline">(optional)</span>
        <input bind:value={auth.audience} placeholder="https://api.example.com" />
      </label>
    </div>

    <button type="button" class="adv-toggle" on:click={() => showAdvanced = !showAdvanced}>
      {showAdvanced ? '▾' : '▸'} Advanced token settings
    </button>
    {#if showAdvanced}
      <div class="row">
        <label>Token field <span class="hint-inline">(dot path in response)</span>
          <input bind:value={auth.token_field} placeholder="access_token" />
        </label>
        <label class="narrow">Body format
          <select bind:value={auth.body_format}>
            <option value="form">Form (OAuth 2.0)</option>
            <option value="json">JSON</option>
          </select>
        </label>
      </div>
      <div class="row">
        <label>Send token in header
          <input bind:value={auth.header_name} placeholder="Authorization" />
        </label>
        <label class="narrow">Prefix
          <input bind:value={auth.token_prefix} placeholder="Bearer" />
        </label>
      </div>
      <label>Extra token fields <span class="hint-inline">(JSON, optional)</span>
        <textarea bind:value={extraParamsRaw} rows="2" spellcheck="false" placeholder={'{"resource": "products"}'}></textarea>
      </label>
      <label>Token request headers <span class="hint-inline">(JSON, optional)</span>
        <textarea bind:value={tokenHeadersRaw} rows="2" spellcheck="false" placeholder={'{"X-Tenant": "acme"}'}></textarea>
      </label>
      {#if mapError}<p class="err">{mapError}</p>{/if}
    {/if}
  {/if}
</fieldset>

<style>
  .auth { border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px 14px; margin: 0;
          display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  legend { font-size: 12px; font-weight: 600; color: var(--text-3); padding: 0 6px; }
  label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--text-3); flex: 1; min-width: 0; }
  .row { display: flex; gap: 10px; }
  .narrow { flex: 0 0 170px; }
  .seg { display: inline-flex; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; align-self: flex-start; }
  .seg button { background: none; border: 0; padding: 6px 14px; font-size: 12px; color: var(--text-3); cursor: pointer; }
  .seg button + button { border-left: 1px solid var(--border); }
  .seg button.sel { background: var(--accent, #4338ca); color: #fff; }
  .hint { font-size: 11px; color: var(--text-5); margin: 0; }
  .hint-inline { font-size: 11px; color: var(--text-5); font-weight: 400; }
  .req { color: var(--danger, #dc2626); }
  .adv-toggle { align-self: flex-start; background: none; border: 0; padding: 0; font-size: 12px; color: var(--text-3); cursor: pointer; }
  .err { font-size: 11px; color: var(--danger, #dc2626); margin: 0; }
</style>
