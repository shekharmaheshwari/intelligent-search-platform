<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
-->

<!--
  The S3 connector's form fields, shared by the create wizard, the rebuild panel
  and the Connector tab so the three stay identical. Owns no buttons and makes no
  API calls — the host binds ``state`` and decides what to do with it.
-->
<script lang="ts">
  import type { S3State } from './S3ConnectorTab.helpers';
  import { S3_SUPPORTED_TYPES, S3_MAX_OBJECTS_LIMIT, S3_MAX_OBJECT_MB_LIMIT } from './S3ConnectorTab.helpers';

  export let state: S3State;
  /**
   * Show the per-run credential inputs. False on the Connector tab, where saving
   * runs nothing and the backend would discard them anyway.
   */
  export let showCredentials = true;

  let showAdvanced = Boolean(state.endpointUrl || state.rootKey);
</script>

<div class="s3-fields">
  <div class="row-2">
    <label class="field">
      <span>Bucket <span class="req">*</span></span>
      <input bind:value={state.bucket} placeholder="my-company-catalog" autocomplete="off" spellcheck="false" />
    </label>
    <label class="field">
      <span>Prefix <span class="hint">(folder — blank for whole bucket)</span></span>
      <input bind:value={state.prefix} placeholder="exports/products/" autocomplete="off" spellcheck="false" />
    </label>
  </div>

  <label class="field">
    <span>Region <span class="hint">(blank = backend default)</span></span>
    <input bind:value={state.region} placeholder="us-east-1" autocomplete="off" spellcheck="false" />
  </label>

  {#if showCredentials}
    <div class="creds">
      <div class="group-label">AWS credentials <span class="hint">(optional)</span></div>
      <p class="note">
        Used for this run only and <strong>not saved</strong> — enter them again for each rebuild.
        Leave blank to use the backend's own AWS identity (IAM role or its environment).
        Needs <code>s3:ListBucket</code> on the bucket and <code>s3:GetObject</code> on the prefix.
      </p>
      <div class="row-2">
        <label class="field">
          <span>Access key ID</span>
          <input bind:value={state.accessKeyId} placeholder="AKIA… or ASIA…" autocomplete="off" spellcheck="false" autocapitalize="off" />
        </label>
        <label class="field">
          <span>Secret access key</span>
          <input type="password" bind:value={state.secretAccessKey} autocomplete="new-password" spellcheck="false" />
        </label>
      </div>
      <label class="field">
        <span>Session token <span class="hint">(only for temporary STS / SSO credentials)</span></span>
        <input type="password" bind:value={state.sessionToken} autocomplete="new-password" spellcheck="false" />
      </label>
    </div>
  {:else}
    <p class="note">
      Credentials are not stored with the connector. Enter an access key when you run a rebuild,
      or leave it blank there to use the backend's own AWS identity (IAM role or its environment).
    </p>
  {/if}

  <p class="hint types">
    Reads {S3_SUPPORTED_TYPES}. Other files (images, archives, scanned PDFs without text) are skipped.
    Long documents are split into several search results rather than cut short.
  </p>

  <div class="row-2">
    <label class="field">
      <span>Only keys containing <span class="hint">(comma-separated)</span></span>
      <input bind:value={state.includePatterns} placeholder=".json, /2026/" autocomplete="off" spellcheck="false" />
    </label>
    <label class="field">
      <span>Skip keys containing <span class="hint">(comma-separated)</span></span>
      <input bind:value={state.excludePatterns} placeholder="/archive/, _draft" autocomplete="off" spellcheck="false" />
    </label>
  </div>

  <label class="check">
    <input type="checkbox" bind:checked={state.readAll} />
    <span>
      Read all matching files
      <span class="hint">(no file-count limit — a large bucket can take a long time and use many embedding calls)</span>
    </span>
  </label>

  <div class="row-2">
    <label class="field" class:dimmed={state.readAll}>
      <span>Max objects {#if state.readAll}<span class="hint">(ignored — reading all)</span>{/if}</span>
      <input type="number" bind:value={state.maxObjects} min="1" max={S3_MAX_OBJECTS_LIMIT} disabled={state.readAll} />
    </label>
    <label class="field">
      <span>Max object size <span class="hint">(MB — larger files are skipped)</span></span>
      <input type="number" bind:value={state.maxObjectMb} min="1" max={S3_MAX_OBJECT_MB_LIMIT} />
    </label>
  </div>

  <div class="group-label">Record fields <span class="hint">(for JSON, JSONL and CSV — text and HTML files map automatically)</span></div>
  <div class="row-2">
    <label class="field"><span>Title field</span><input bind:value={state.titleField} placeholder="title" autocomplete="off" spellcheck="false" /></label>
    <label class="field"><span>Content field</span><input bind:value={state.contentField} placeholder="content" autocomplete="off" spellcheck="false" /></label>
    <label class="field"><span>URL field <span class="hint">(s3:// path if absent)</span></span><input bind:value={state.urlField} placeholder="url" autocomplete="off" spellcheck="false" /></label>
    <label class="field"><span>ID field <span class="hint">(auto if absent)</span></span><input bind:value={state.idField} placeholder="id" autocomplete="off" spellcheck="false" /></label>
  </div>

  <button type="button" class="adv-toggle" aria-expanded={showAdvanced} on:click={() => showAdvanced = !showAdvanced}>
    {showAdvanced ? '▾' : '▸'} Advanced
  </button>
  {#if showAdvanced}
    <label class="field">
      <span>JSON root key <span class="hint">(blank = auto-detect)</span></span>
      <input bind:value={state.rootKey} placeholder="items" autocomplete="off" spellcheck="false" />
    </label>
    <label class="field">
      <span>Endpoint URL <span class="hint">(S3-compatible stores such as MinIO — blank for AWS)</span></span>
      <input bind:value={state.endpointUrl} placeholder="http://localhost:9000" autocomplete="off" spellcheck="false" />
    </label>
  {/if}
</div>

<style>
  .s3-fields { display: flex; flex-direction: column; gap: 11px; }
  .row-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  @media (max-width: 520px) { .row-2 { grid-template-columns: 1fr; } }
  .field { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-4); margin: 0; }
  .field input {
    background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px;
    padding: 7px 10px; color: var(--text-2); font-size: 12px; font-family: inherit;
    width: 100%; box-sizing: border-box;
  }
  .field input:focus { outline: none; border-color: var(--accent); }
  .hint { font-size: 10px; color: var(--text-5); font-weight: 400; }
  .check { display: flex; align-items: flex-start; gap: 8px; font-size: 12px; color: var(--text-4); cursor: pointer; margin: 0; }
  .check input { accent-color: var(--accent); margin: 2px 0 0; flex-shrink: 0; }
  .dimmed { opacity: 0.5; }
  .types { margin: -4px 0 0; font-size: 11px; }
  .req { color: var(--danger-text); }
  .note {
    margin: 0; padding: 9px 12px; font-size: 11.5px; line-height: 1.5; color: var(--text-4);
    background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px;
  }
  .note code { font-size: 11px; color: var(--text-2); }
  .group-label { font-size: 12px; color: var(--text-4); margin-top: 2px; }
  .creds {
    display: flex; flex-direction: column; gap: 10px;
    padding: 12px; border: 1px solid var(--border); border-radius: 8px;
  }
  .creds .group-label { margin-top: 0; font-weight: 600; }
  .adv-toggle {
    align-self: flex-start; background: none; border: none; padding: 2px 0;
    color: var(--text-5); font-size: 11px; cursor: pointer; font-family: inherit;
  }
  .adv-toggle:hover { color: var(--accent); }
</style>
