<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  "AI agents" panel: lets a store owner allow shopping agents (Claude, ChatGPT,
  personal agents such as Meta Muse) to search this page's catalogue through a
  public, read-only MCP endpoint, and shows how to connect one.
-->
<script lang="ts">
  import { fetchAgentAccess, setAgentAccess, type AgentAccess } from '../../lib/repository/agentsRepository.js';

  export let pageId: string;

  let access: AgentAccess | null = null;
  let error   = '';
  let busy    = false;
  let copied  = '';

  $: load(pageId);

  async function load(id: string) {
    access = null; error = '';
    if (!id) return;
    try { access = await fetchAgentAccess(id); }
    catch (e: any) { error = e?.message ?? 'Could not load AI agent access.'; }
  }

  async function toggle() {
    if (!access) return;
    busy = true; error = '';
    try { access = await setAgentAccess(pageId, !access.enabled); }
    catch (e: any) { error = e?.message ?? 'Could not change AI agent access.'; }
    finally { busy = false; }
  }

  function copy(label: string, text: string) {
    navigator.clipboard.writeText(text);
    copied = label;
    setTimeout(() => copied = '', 2000);
  }

  $: claudeCmd = access ? `claude mcp add --transport http store ${access.mcp_url}` : '';
</script>

<div class="agents">
  <div class="head">
    <div>
      <strong>AI agents</strong>
      <span class="sub">Let shopping agents search this page's catalogue (read-only).</span>
    </div>
    {#if access?.supported}
      <label class="switch" title={access.enabled ? 'Turn off' : 'Turn on'}>
        <input type="checkbox" checked={access.enabled} disabled={busy} on:change={toggle} />
        <span>{access.enabled ? 'On' : 'Off'}</span>
      </label>
    {/if}
  </div>

  {#if !pageId}
    <p class="note">Publish the page first, then turn on AI agents.</p>
  {:else if error}
    <p class="err">{error}</p>
  {:else if !access}
    <p class="note">Loading…</p>
  {:else if !access.supported}
    <p class="note">{access.reason}</p>
  {:else if !access.enabled}
    <p class="note">
      When on, agents such as Claude, ChatGPT or a personal shopping agent can search, read product
      details and compare products from this page's index through MCP. They see the same data shoppers
      see on the page. They cannot buy or change anything.
    </p>
  {:else}
    <div class="row">
      <span class="label">MCP endpoint</span>
      <code>{access.mcp_url}</code>
      <button on:click={() => copy('mcp', access.mcp_url)}>{copied === 'mcp' ? '✓ Copied' : 'Copy'}</button>
    </div>
    <div class="row">
      <span class="label">Agent discovery</span>
      <a href={access.discovery_url} target="_blank" rel="noopener"><code>{access.discovery_url}</code></a>
      <button on:click={() => copy('disc', access.discovery_url)}>{copied === 'disc' ? '✓ Copied' : 'Copy'}</button>
    </div>
    <div class="row">
      <span class="label">Try in Claude Code</span>
      <code>{claudeCmd}</code>
      <button on:click={() => copy('cc', claudeCmd)}>{copied === 'cc' ? '✓ Copied' : 'Copy'}</button>
    </div>
    <ul class="facts">
      <li>Tools: {access.tools.join(', ')}. Read-only; no cart or checkout.</li>
      <li>No key needed; limited to {access.rate_limit_per_minute} requests per minute per agent address.</li>
      <li>The published page links to the discovery document, so agents that visit it can find the endpoint.</li>
      <li>Hosted agents (ChatGPT, Claude.ai, Meta Muse) need these URLs on a public HTTPS address.
        Listing your store with Meta Muse is done in Meta's developer program.</li>
    </ul>
  {/if}
</div>

<style>
  .agents { background: #fff; border-bottom: 1px solid #e5e7eb; padding: 10px 20px; font-size: 12px; color: #374151; }
  .head   { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 6px; }
  .head strong { font-size: 13px; color: #111; margin-right: 8px; }
  .sub    { color: #6b7280; }
  .switch { display: flex; align-items: center; gap: 6px; cursor: pointer; font-weight: 600; }
  .note   { color: #6b7280; margin: 4px 0; line-height: 1.5; max-width: 760px; }
  .err    { color: #b91c1c; margin: 4px 0; }
  .row    { display: flex; align-items: center; gap: 10px; margin: 4px 0; }
  .label  { width: 120px; flex-shrink: 0; color: #6b7280; font-weight: 600; }
  code    { background: #f3f4f6; padding: 3px 6px; border-radius: 4px; font-size: 11px; overflow: hidden;
            text-overflow: ellipsis; white-space: nowrap; max-width: 560px; display: inline-block; }
  a       { color: inherit; }
  button  { padding: 3px 10px; border: 1px solid #d1d5db; border-radius: 4px; background: #fff;
            font-size: 11px; cursor: pointer; }
  .facts  { margin: 6px 0 2px 18px; color: #6b7280; line-height: 1.6; }
</style>
