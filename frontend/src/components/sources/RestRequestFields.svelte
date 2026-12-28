<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The REST request: method, endpoint URL, headers (JSON) and body.
  Shared by the Rebuild panel and the Connector tab.
-->
<script lang="ts">
  export let url = '';
  export let method = 'GET';
  export let headersRaw = '{}';
  export let body = '';
</script>

<div class="field-row">
  <label class="field" style="flex:0 0 90px">
    Method
    <select bind:value={method}>
      <option>GET</option><option>POST</option><option>PUT</option>
    </select>
  </label>
  <label class="field" style="flex:1">
    Endpoint URL <span class="req">*</span>
    <input bind:value={url} placeholder="https://api.example.com/data" />
  </label>
</div>

<label class="field">
  Headers <span class="hint-inline">(JSON)</span>
  <textarea bind:value={headersRaw} rows="3" spellcheck="false"
    placeholder={'{\n  "Authorization": "Bearer TOKEN"\n}'} />
</label>

<label class="field">
  Request body <span class="hint-inline">(JSON — sent for POST/PUT)</span>
  <textarea bind:value={body} rows="3" spellcheck="false"
    placeholder={'{\n  "familyCategory": "CELLPHONES",\n  "pageNumber": "1"\n}'} />
</label>

<style>
  .hint-inline { font-size: 10px; color: var(--text-5); font-weight: 400; }
  .req { color: var(--danger-text); }
  .field-row { display: flex; gap: 10px; align-items: flex-end; }
  .field { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-4); }
  .field input, .field select, .field textarea {
    background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 7px 10px;
    color: var(--text-2); font-size: 12px; font-family: inherit; resize: vertical;
  }
  .field textarea { font-family: 'SF Mono', monospace; font-size: 11px; }
  .field input:focus, .field select:focus, .field textarea:focus { outline: none; border-color: var(--accent); }
</style>
