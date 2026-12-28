<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Paste a curl command to fill the REST request fields (method, URL, headers, body).
  Shared by the Rebuild panel, the Connector tab and the Create Index wizard.
-->
<script lang="ts">
  import { parseCurl } from './RebuildPanel.helpers';

  export let url = '';
  export let method = 'GET';
  export let headersRaw = '{}';
  export let body = '';
  export let disabled = false;

  const placeholder = `curl -X POST 'https://api.example.com/items' -H 'Authorization: Bearer TOKEN' -d '{"key": "value"}'`;
  let input = '';
  let error = '';

  function apply(raw: string) {
    const r = parseCurl(raw);
    if (r.error) { error = r.error; return; }
    error = '';
    method = r.method; url = r.url; headersRaw = r.headersRaw; body = r.body;
    input = '';
  }

  /** A pasted curl command is parsed at once instead of being inserted. */
  function onPaste(e: ClipboardEvent) {
    const text = e.clipboardData?.getData('text') ?? '';
    if (text.trim().startsWith('curl')) { e.preventDefault(); apply(text); }
  }
</script>

<div class="paste-curl-wrap">
  <div class="paste-curl-label"><span class="paste-icon">⎘</span> Paste a curl command to auto-fill all fields</div>
  <textarea
    class="paste-curl-input"
    aria-label="Paste a curl command"
    bind:value={input}
    on:paste={onPaste}
    on:input={(e) => { const v = e.currentTarget.value; if (v.trim()) apply(v); }}
    {placeholder}
    rows="2"
    spellcheck="false"
    {disabled}
  ></textarea>
  {#if error}<p class="parse-err">{error}</p>{/if}
</div>

<div class="divider"><span>or fill manually</span></div>

<style>
  .paste-curl-wrap { display: flex; flex-direction: column; gap: 6px; }
  .paste-curl-label {
    display: flex; align-items: center; gap: 6px;
    font-size: 12px; font-weight: 600; color: var(--accent);
  }
  .paste-icon { font-size: 14px; }
  .paste-curl-input {
    width: 100%;
    background: var(--bg);
    border: 1.5px dashed var(--accent-border);
    border-radius: 8px;
    padding: 10px 12px;
    color: var(--text-2);
    font-family: 'SF Mono', 'Fira Code', monospace;
    font-size: 11px;
    resize: none;
    line-height: 1.5;
    transition: border-color 0.15s;
    box-sizing: border-box;
  }
  .paste-curl-input:focus { outline: none; border-color: var(--accent); border-style: solid; }
  .paste-curl-input::placeholder { color: var(--text-7); }
  .parse-err { margin: 0; font-size: 11px; color: var(--danger-text); }

  .divider {
    display: flex; align-items: center; gap: 10px;
    color: var(--text-7); font-size: 11px;
    text-transform: uppercase; letter-spacing: 0.5px;
  }
  .divider::before, .divider::after { content: ''; flex: 1; height: 1px; background: var(--border); }
  .divider span { flex-shrink: 0; }
</style>
