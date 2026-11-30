// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
/**
 * Photo search helpers: validate the shopper's picture, shrink it in the
 * browser, and pick an image out of a paste or drop.
 */

/** Formats ISP accepts. */
export const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp', 'image/gif', 'image/bmp'];
/** Largest original photo accepted (it is resized before upload). */
export const MAX_IMAGE_FILE_BYTES = 20 * 1024 * 1024;
/** Longest side, in px, of the photo sent to ISP. */
export const UPLOAD_MAX_SIDE = 512;

/** Why a file can't be used for photo search, or `null` when it is fine. */
export function validateImageFile(file: { type: string; size: number }): string | null {
  if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) return 'Please use a JPEG, PNG or WebP photo.';
  if (file.size > MAX_IMAGE_FILE_BYTES) return 'That photo is too large (over 20 MB).';
  return null;
}

/** Size that fits `w×h` inside `max×max`, keeping the aspect ratio and never upscaling. */
export function scaledSize(w: number, h: number, max = UPLOAD_MAX_SIDE): { width: number; height: number } {
  const scale = Math.min(1, max / Math.max(w, h));
  return { width: Math.max(1, Math.round(w * scale)), height: Math.max(1, Math.round(h * scale)) };
}

/** Shrink a photo to ≤512px and return it as a JPEG data URL (~30–60 KB). */
export async function fileToSearchDataUrl(file: Blob, max = UPLOAD_MAX_SIDE): Promise<string> {
  const bitmap = await createImageBitmap(file);
  try {
    const { width, height } = scaledSize(bitmap.width, bitmap.height, max);
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas is not available');
    ctx.fillStyle = '#fff';            // transparent PNGs → white background, not black
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(bitmap, 0, 0, width, height);
    return canvas.toDataURL('image/jpeg', 0.85);
  } finally {
    bitmap.close();
  }
}

/** First image file in a paste or drop, if any. */
export function imageFromTransfer(data: DataTransfer | null | undefined): File | null {
  if (!data) return null;
  for (const item of Array.from(data.items ?? [])) {
    if (item.kind === 'file' && item.type.startsWith('image/')) {
      const f = item.getAsFile();
      if (f) return f;
    }
  }
  for (const f of Array.from(data.files ?? [])) {
    if (f.type.startsWith('image/')) return f;
  }
  return null;
}
