<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Announcement, variant "rotating": one message at a time, advancing every
  `interval` seconds (3–15, default 5). Pauses while hovered or focused and
  doesn't auto-advance when the visitor prefers reduced motion. Optional arrows.
-->
<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import type { Section } from '../../../lib/layout/schema.js';

  export let section: Section;

  $: messages = ((section.content.messages as string[] | undefined) ?? []).filter(m => m?.trim());
  $: seconds  = Math.min(15, Math.max(3, Number(section.style.settings.interval) || 5));
  $: arrows   = section.style.settings.arrows === true;

  let index = 0;
  let paused = false;
  let reducedMotion = false;
  let timer: ReturnType<typeof setInterval> | undefined;

  $: if (index >= messages.length) index = 0;
  $: auto = messages.length > 1 && !paused && !reducedMotion;
  $: restart(auto, seconds);

  function restart(on: boolean, s: number) {
    clearInterval(timer);
    timer = on ? setInterval(() => step(1), s * 1000) : undefined;
  }
  function step(by: number) {
    index = (index + by + messages.length) % messages.length;
  }

  onMount(() => {
    reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  });
  onDestroy(() => clearInterval(timer));
</script>

{#if messages.length}
  <div class="announce isp-announcement isp-announcement--rotating" role="region" aria-roledescription="carousel"
       aria-label="Announcements"
       on:mouseenter={() => (paused = true)} on:mouseleave={() => (paused = false)}
       on:focusin={() => (paused = true)} on:focusout={() => (paused = false)}>
    {#if arrows && messages.length > 1}
      <button class="arrow" type="button" aria-label="Previous announcement" on:click={() => step(-1)}>‹</button>
    {/if}
    <!-- Announce changes only when the visitor moved it, not on every automatic step. -->
    <p class="isp-announcement__item" aria-live={auto ? 'off' : 'polite'}>
      {#key index}<span class="msg">{messages[index]}</span>{/key}
    </p>
    {#if arrows && messages.length > 1}
      <button class="arrow" type="button" aria-label="Next announcement" on:click={() => step(1)}>›</button>
    {/if}
  </div>
{/if}

<style>
  .announce { display:flex; align-items:center; justify-content:center; gap:12px; padding:9px max(var(--side-pad), 16px);
              background:var(--announce-bg); color:var(--announce-fg); font-size:13px; font-weight:500; line-height:1.4; }
  p         { flex:1; margin:0; min-width:0; text-align:center; }
  .msg      { display:inline-block; animation:isp-announce-in 0.35s ease; }
  .arrow    { flex:none; width:24px; height:24px; padding:0; border:none; border-radius:50%; background:none;
              color:inherit; font-size:18px; line-height:1; cursor:pointer; opacity:0.75; }
  .arrow:hover, .arrow:focus-visible { opacity:1; background:color-mix(in srgb, currentColor 14%, transparent); }
  @keyframes isp-announce-in { from { opacity:0; transform:translateY(4px); } to { opacity:1; transform:none; } }
  @media (prefers-reduced-motion: reduce) { .msg { animation:none; } }
</style>
