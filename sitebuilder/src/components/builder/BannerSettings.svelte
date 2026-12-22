<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0
  Settings for one banner block: layout, colours, text, image, button. Drag it on the canvas to move it.
-->
<script lang="ts">
  import { get } from 'svelte/store';
  import OptionButtons from './OptionButtons.svelte';
  import { savedPageId } from '../../lib/stores/builderStore.js';
  import { defaultBanner, safeLink, type BannerContent, type BannerLayout, type BannerStyle } from '../../lib/banner/banner.js';
  import { patchBanner, removeBanner } from '../../lib/controller/bannerController.js';
  import { bannerImageToDataUrl } from '../../lib/banner/bannerImage.js';
  import { safeImage } from '../../lib/helpers/themeHelper.js';

  export let id: string;
  export let banner: BannerContent | undefined;

  const LAYOUTS: { value: BannerLayout; label: string }[] = [
    { value: 'image-right', label: 'Right' }, { value: 'image-left', label: 'Left' }, { value: 'background', label: 'Behind text' }];
  const STYLES: { value: BannerStyle; label: string }[] = [
    { value: 'light', label: 'Light' }, { value: 'accent', label: 'Accent' }, { value: 'dark', label: 'Dark' }];

  $: b = { ...defaultBanner(), ...banner };
  $: isUpload = b.image.startsWith('data:');
  $: linkBad = !!b.button_url && !safeLink(b.button_url);
  let fileEl: HTMLInputElement;
  // The panel is reused when another banner is selected, so an upload remembers its own banner and page.
  let uploadFor: string | null = null;
  let imageError = '';
  $: busy = uploadFor === id;
  $: id, (imageError = '');

  const set = (patch: Partial<BannerContent>) => patchBanner(id, patch);
  async function onFile(file: File | undefined) {
    if (!file) return;
    const target = id, page = get(savedPageId);
    uploadFor = target; imageError = '';
    try {
      const image = await bannerImageToDataUrl(file);
      // patchBanner skips a banner that was removed meanwhile.
      if (get(savedPageId) === page) patchBanner(target, { image });
    } catch (e) {
      if (id === target) imageError = e instanceof Error ? e.message : String(e);
    } finally {
      if (uploadFor === target) uploadFor = null;
      if (fileEl) fileEl.value = '';
    }
  }
  function onUrl(v: string) {
    const url = v.trim();
    imageError = url && !safeImage(url) ? 'Use an https:// image address.' : '';
    if (!imageError) set({ image: url });
  }
</script>

<div class="field-group">
  <span class="group-label">Image position</span>
  <OptionButtons options={LAYOUTS} value={b.layout} on:change={e => set({ layout: e.detail })} />
</div>
<div class="field-group">
  <span class="group-label">Colours</span>
  <OptionButtons options={STYLES} value={b.style} on:change={e => set({ style: e.detail })} />
</div>

<label class="field-group">Title
  <input type="text" maxlength="120" value={b.title} on:input={e => set({ title: e.currentTarget.value })} />
</label>
<label class="field-group">Text
  <textarea rows="3" maxlength="600" value={b.text} on:input={e => set({ text: e.currentTarget.value })}></textarea>
</label>

<div class="field-group">
  <span class="group-label">Image</span>
  {#if safeImage(b.image)}
    <div class="thumb"><img src={safeImage(b.image)} alt="" /><button aria-label="Remove image" on:click={() => set({ image: '' })}>✕</button></div>
  {/if}
  <button class="upload-btn" on:click={() => fileEl.click()} disabled={busy}>{busy ? 'Processing…' : b.image ? 'Replace…' : 'Upload…'}</button>
  <input bind:this={fileEl} type="file" accept="image/png,image/jpeg,image/webp,image/gif" hidden on:change={e => onFile(e.currentTarget.files?.[0])} />
  <input type="text" placeholder="…or paste an https:// image URL" value={isUpload ? '' : b.image} on:change={e => onUrl(e.currentTarget.value)} />
  <input type="text" maxlength="200" placeholder="Describe the image (for screen readers)" value={b.image_alt}
         on:input={e => set({ image_alt: e.currentTarget.value })} />
  {#if imageError}<span class="err">{imageError}</span>{/if}
  <span class="hint">No image: the text is shown centred.</span>
</div>

<div class="field-group">
  <span class="group-label">Button <span class="hint">(optional)</span></span>
  <input type="text" maxlength="40" placeholder="Label, e.g. Shop now" value={b.button_label} on:input={e => set({ button_label: e.currentTarget.value })} />
  <input type="text" placeholder="Link: /page, https://…, #section or mailto:" value={b.button_url} on:input={e => set({ button_url: e.currentTarget.value })} />
  {#if linkBad}<span class="err">Use a link starting with /, https://, # or mailto:.</span>{/if}
</div>

<span class="hint">Drag the banner on the canvas to move it anywhere on the page.</span>
<button class="remove" on:click={() => removeBanner(id)}>Remove banner</button>

<style>
  .field-group { display: flex; flex-direction: column; gap: 6px; font-size: 12px; font-weight: 600; color: #374151; }
  .group-label { font-size: 12px; font-weight: 600; color: #374151; }
  input, textarea { padding: 6px 8px; border: 1px solid #d1d5db; border-radius: 6px; font: inherit; font-size: 13px; font-weight: 400; }
  .hint   { font-weight: 400; font-size: 11px; color: #9ca3af; }
  .err    { font-weight: 400; font-size: 11px; color: #dc2626; }
  .thumb  { position: relative; }
  .thumb img { width: 100%; max-height: 120px; object-fit: cover; border-radius: 6px; display: block; }
  .thumb button { position: absolute; top: 4px; right: 4px; border: none; border-radius: 50%; width: 22px; height: 22px; background: #fff; cursor: pointer; }
  .upload-btn { align-self: flex-start; padding: 6px 12px; border: 1px solid #d1d5db; border-radius: 6px; background: #fff; cursor: pointer; font-size: 12px; }
  .remove { align-self: flex-start; background: none; border: none; color: #dc2626; cursor: pointer; padding: 0; font-size: 12px; }
</style>
