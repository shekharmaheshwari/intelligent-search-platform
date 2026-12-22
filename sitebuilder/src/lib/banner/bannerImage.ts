// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/** Turn an uploaded banner photo into a data URL small enough for the page config (backend cap 350k chars). */
import { loadImage, readAsDataUrl } from '../helpers/logoUpload.js';

const MAX_CHARS = 340_000;
const MAX_WIDTH = 1600;
const MAX_HEIGHT = 1000;

export async function bannerImageToDataUrl(file: File): Promise<string> {
  if (!/^image\/(png|jpeg|webp|gif)$/.test(file.type)) throw new Error('Use a PNG, JPEG, WebP or GIF image.');
  const img = await loadImage(await readAsDataUrl(file));
  let scale = Math.min(1, MAX_WIDTH / img.naturalWidth, MAX_HEIGHT / img.naturalHeight);
  const canvas = document.createElement('canvas');
  // Shrink and lower quality until it fits.
  for (let attempt = 0; attempt < 6; attempt++) {
    canvas.width  = Math.max(1, Math.round(img.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
    canvas.getContext('2d')!.drawImage(img, 0, 0, canvas.width, canvas.height);
    for (const q of [0.85, 0.7, 0.55]) {
      let out = canvas.toDataURL('image/webp', q);
      if (!out.startsWith('data:image/webp')) out = canvas.toDataURL('image/jpeg', q);
      if (out.length <= MAX_CHARS) return out;
    }
    scale *= 0.75;
  }
  throw new Error('That image is too large even after resizing — try a smaller one.');
}
