<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  newsletter: title, text, action (the provider's https form URL), button_label; variants inline | card.
  ISP stores no emails: the form posts straight to the provider. Without an https action nothing is drawn.
-->
<script lang="ts">
  import type { Section } from '../../../lib/layout/schema.js';
  import Block from '../parts/Block.svelte';
  import { str } from '../parts/content.js';
  export let section: Section;
  $: action = /^https:\/\/\S+$/i.test(str(section.content.action)) ? str(section.content.action) : '';
  const id = `nl-${Math.random().toString(36).slice(2, 8)}`;
</script>

{#if action}
  <Block {section} name="isp-newsletter">
    <div class="box" class:card={section.style.variant === 'card'}>
      <div>
        {#if str(section.content.title)}<h2 class="isp-newsletter__title">{str(section.content.title, 120)}</h2>{/if}
        {#if str(section.content.text)}<p>{str(section.content.text, 300)}</p>{/if}
      </div>
      <form method="post" action={action} target="_blank" rel="noopener">
        <label class="sr" for={id}>Email address</label>
        <input id={id} type="email" name="email" required autocomplete="email" placeholder="you@example.com" />
        <button type="submit">{str(section.content.button_label, 30) || 'Sign up'}</button>
      </form>
    </div>
  </Block>
{/if}

<style>
  .box   { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:16px 32px; }
  .card  { padding:clamp(20px, 4vw, 40px); background:var(--surface); border:1px solid var(--border); border-radius:var(--radius-card); }
  h2     { margin:0 0 6px; font-family:var(--font-heading, inherit); font-size:24px; }
  p      { margin:0; color:var(--text-muted); }
  form   { display:flex; gap:8px; flex:1; max-width:440px; min-width:260px; }
  input  { flex:1; min-width:0; padding:11px 16px; border:1px solid var(--border); border-radius:var(--btn-radius); background:var(--surface); color:var(--text); font:inherit; }
  button { padding:11px 22px; border:none; border-radius:var(--btn-radius); background:var(--accent); color:var(--on-accent); font:inherit; font-weight:600; cursor:pointer; }
  .sr    { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0); white-space:nowrap; }
</style>
