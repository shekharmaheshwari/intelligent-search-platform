// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
/** Turn an uploaded logo into a small data URL that fits in the page config. */

const MAX_BYTES  = 340_000;       // backend caps logo_image at 350k chars
const MAX_HEIGHT = 160;           // ~2x the largest logo height, for sharp retina rendering
const MAX_WIDTH  = 640;

export function readAsDataUrl(file: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload  = () => resolve(String(r.result));
    r.onerror = () => reject(new Error('Could not read that file.'));
    r.readAsDataURL(file);
  });
}

export function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload  = () => resolve(img);
    img.onerror = () => reject(new Error("That file doesn't look like an image."));
    img.src = src;
  });
}

export async function logoToDataUrl(file: File): Promise<string> {
  if (!/^image\/(png|jpeg|webp|gif|svg\+xml)$/.test(file.type)) {
    throw new Error('Use a PNG, JPEG, WebP, GIF or SVG image.');
  }
  // SVGs stay vector (scripts never run inside <img>).
  if (file.type === 'image/svg+xml') {
    if (file.size > MAX_BYTES * 0.7) throw new Error('That SVG is too large — keep it under 230 KB.');
    return readAsDataUrl(file);
  }
  const img   = await loadImage(await readAsDataUrl(file));
  const scale = Math.min(1, MAX_HEIGHT / img.naturalHeight, MAX_WIDTH / img.naturalWidth);
  const canvas = document.createElement('canvas');
  canvas.width  = Math.max(1, Math.round(img.naturalWidth * scale));
  canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
  canvas.getContext('2d')!.drawImage(img, 0, 0, canvas.width, canvas.height);
  // WebP keeps transparency and is small; fall back to PNG where unsupported.
  let out = canvas.toDataURL('image/webp', 0.9);
  if (!out.startsWith('data:image/webp')) out = canvas.toDataURL('image/png');
  if (out.length > MAX_BYTES) throw new Error('That logo is too large even after resizing — try a simpler image.');
  return out;
}
