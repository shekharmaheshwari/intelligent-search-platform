<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  Shared dialog shell (backdrop + box) for the create-index wizard and the
  Rebuild dialog, so both have the same width, height limit and look.

  The backdrop is moved to <body> so a dialog opened from inside a page
  (e.g. Rebuild in the source view) covers the whole window instead of being
  clipped under the top bar.

  Usage:
    <Modal on:close={...} closeOnBackdrop>
      <MyDialogContent />   (lays out its own header / scrolling body)
    </Modal>
-->
<script lang="ts">
  import { createEventDispatcher } from 'svelte';

  /** Close when the backdrop is clicked (off for forms that would lose input). */
  export let closeOnBackdrop = false;

  const dispatch = createEventDispatcher<{ close: void }>();

  function portal(node: HTMLElement) {
    document.body.appendChild(node);
    return { destroy: () => node.remove() };
  }

  function onBackdrop() { if (closeOnBackdrop) dispatch('close'); }
  function onKey(e: KeyboardEvent) { if (e.key === 'Escape' && closeOnBackdrop) dispatch('close'); }
</script>

<svelte:window on:keydown={onKey} />

<!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
<div class="modal-backdrop" use:portal on:click|self={onBackdrop}>
  <div class="modal-box" role="dialog" aria-modal="true">
    <slot />
  </div>
</div>

<style>
  .modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.75);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 16px;
    z-index: 300;
  }
  .modal-box {
    background: var(--bg-3);
    border: 1px solid var(--border-2);
    border-radius: 12px;
    width: 760px;
    max-width: 95vw;
    max-height: 92vh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
</style>
