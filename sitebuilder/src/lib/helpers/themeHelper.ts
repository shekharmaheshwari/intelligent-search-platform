// Copyright 2026 Shekhar Maheshwari & Vipin Mishra
// SPDX-License-Identifier: Apache-2.0
import type { FontKey, PageWidth, ThemeConfig } from '../types.js';

export const FONTS: Record<FontKey, { label: string; stack: string; google?: string }> = {
  inter:    { label: 'Inter',            stack: "'Inter', system-ui, sans-serif",            google: 'Inter:wght@400;500;600;700;800' },
  system:   { label: 'System default',   stack: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif" },
  dm_sans:  { label: 'DM Sans',          stack: "'DM Sans', system-ui, sans-serif",          google: 'DM+Sans:wght@400;500;600;700;800' },
  poppins:  { label: 'Poppins',          stack: "'Poppins', system-ui, sans-serif",          google: 'Poppins:wght@400;500;600;700;800' },
  lora:     { label: 'Lora (serif)',     stack: "'Lora', Georgia, serif",                    google: 'Lora:wght@400;500;600;700' },
  playfair: { label: 'Playfair (serif)', stack: "'Playfair Display', Georgia, serif",        google: 'Playfair+Display:wght@400;500;600;700;800' },
  oswald:        { label: 'Oswald (condensed)',  stack: "'Oswald', 'Arial Narrow', sans-serif",     google: 'Oswald:wght@400;500;600;700' },
  work_sans:     { label: 'Work Sans',           stack: "'Work Sans', system-ui, sans-serif",       google: 'Work+Sans:wght@400;500;600;700;800' },
  anonymous_pro: { label: 'Anonymous Pro (mono)', stack: "'Anonymous Pro', ui-monospace, monospace", google: 'Anonymous+Pro:wght@400;700' },
  inter_tight:   { label: 'Inter Tight',         stack: "'Inter Tight', system-ui, sans-serif",     google: 'Inter+Tight:wght@400;500;600;700;800' },
  space_grotesk: { label: 'Space Grotesk',       stack: "'Space Grotesk', system-ui, sans-serif",   google: 'Space+Grotesk:wght@400;500;600;700' },
};

export const PAGE_WIDTHS: Record<PageWidth, { label: string; css: string }> = {
  narrow:   { label: 'Narrow',   css: '1080px' },
  standard: { label: 'Medium',   css: '1280px' },
  wide:     { label: 'Wide',     css: '1360px' },
  full:     { label: 'Full',     css: '100%' },
};

export const SIDE_PADDING = { none: '0px', small: '12px', normal: '32px' } as const;

const RATIOS = { square: '1 / 1', portrait: '4 / 5', landscape: '4 / 3' } as const;

/** Google Fonts stylesheet URL for the theme's font, or null for the system font. */
export function fontHref(font: FontKey | undefined): string | null {
  const g = FONTS[font ?? 'inter']?.google;
  return g ? `https://fonts.googleapis.com/css2?family=${g}&display=swap` : null;
}

/** Heading and body fonts; '' (or unknown) falls back to the theme's single `font`. */
export function themeFonts(t: Partial<Pick<ThemeConfig, 'font' | 'font_heading' | 'font_body'>> | undefined):
  { heading: FontKey; body: FontKey } {
  const base: FontKey = t?.font && FONTS[t.font] ? t.font : 'inter';
  const pick = (k: FontKey | '' | undefined): FontKey => (k && FONTS[k] ? k : base);
  return { heading: pick(t?.font_heading), body: pick(t?.font_body) };
}

/** One Google Fonts URL for every web font the theme uses, or null when none. */
export function themeFontsHref(t: Parameters<typeof themeFonts>[0]): string | null {
  const { heading, body } = themeFonts(t);
  const families = [...new Set([body, heading])].map(k => FONTS[k].google).filter(Boolean);
  return families.length
    ? `https://fonts.googleapis.com/css2?${families.map(f => `family=${f}`).join('&')}&display=swap`
    : null;
}

/** A colour scheme sets the accent and the three base colours together. */
export interface ColorScheme { label: string; accent: string; background: string; surface: string; text_color: string }

export const SCHEMES: ColorScheme[] = [
  { label: 'Indigo',     accent: '#6366f1', background: '#f7f7f9', surface: '#ffffff', text_color: '#111827' },
  { label: 'Ocean',      accent: '#0e7490', background: '#f2f7f9', surface: '#ffffff', text_color: '#0f2530' },
  { label: 'Forest',     accent: '#15803d', background: '#f4f7f2', surface: '#ffffff', text_color: '#14231a' },
  { label: 'Sunset',     accent: '#ea580c', background: '#fdf7f2', surface: '#ffffff', text_color: '#2a1a10' },
  { label: 'Rose',       accent: '#e11d48', background: '#fdf5f7', surface: '#ffffff', text_color: '#2a1118' },
  { label: 'Sand',       accent: '#a16207', background: '#faf6f0', surface: '#fffdf9', text_color: '#2b2118' },
  { label: 'Mono',       accent: '#111827', background: '#f5f5f5', surface: '#ffffff', text_color: '#111111' },
  { label: 'Midnight',   accent: '#818cf8', background: '#0f1115', surface: '#1a1d24', text_color: '#f3f4f6' },
  { label: 'Espresso',   accent: '#f59e0b', background: '#17120e', surface: '#221b16', text_color: '#f5ede4' },
];

const HEX_RE = /^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
/** Only hex colours reach inline styles — anything else falls back. */
export function safeColor(c: unknown, fallback: string): string {
  return typeof c === 'string' && HEX_RE.test(c.trim()) ? c.trim() : fallback;
}

const IMG_RE = /^(https?:\/\/\S+|data:image\/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/=]+)$/;
/** An http(s) URL or uploaded image data URL, else '' (no image). */
export function safeImage(src: unknown): string {
  return typeof src === 'string' && IMG_RE.test(src.trim()) ? src.trim() : '';
}

function rgb(hex: string): [number, number, number] | null {
  let h = hex.trim().replace('#', '');
  if (h.length === 3 || h.length === 4) h = h.slice(0, 3).split('').map(c => c + c).join('');
  if (h.length === 8) h = h.slice(0, 6);
  if (!/^[0-9a-f]{6}$/i.test(h)) return null;
  const n = parseInt(h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** WCAG relative luminance (0 = black, 1 = white). */
function luminance(hex: string): number | null {
  const c = rgb(hex);
  if (!c) return null;
  const [r, g, b] = c.map(v => { const x = v / 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Black or white — whichever reads better on `bg`. */
export function onColor(bg: string): string {
  const L = luminance(bg);
  if (L == null) return '#ffffff';
  // contrast vs white = 1.05/(L+.05), vs black = (L+.05)/.05
  return 1.05 / (L + 0.05) >= (L + 0.05) / 0.05 ? '#ffffff' : '#111111';
}

/** True for a dark colour (relative luminance below 0.2). */
function isDark(hex: string): boolean {
  const L = luminance(hex);
  return L != null && L < 0.2;
}


const BTN_RADIUS = { pill: '999px', rounded: '10px', square: '3px' } as const;

/**
 * CSS custom properties for `.page`. Colours are sanitised (hex only) before they
 * reach the style attribute. Muted text, borders and sunken fills are mixed from
 * the text and surface colours so dark themes stay readable; text on accent
 * backgrounds is black or white, whichever contrasts better.
 */
export function themeStyle(t: ThemeConfig, accentRaw: string): string {
  const accent  = safeColor(accentRaw, '#6366f1');
  const bg      = safeColor(t.background, '#f7f7f9');
  const surface = safeColor(t.surface, '#ffffff');
  const text    = safeColor(t.text_color, '#111827');
  const onAccent = onColor(accent);
  const compact = t.density === 'compact';
  const card = {
    bordered: { border: 'var(--border)', shadow: 'none',                                    hover: '0 10px 30px #1118270f, 0 2px 6px #1118270a' },
    shadow:   { border: 'transparent',   shadow: '0 1px 3px #11182714, 0 1px 2px #1118270a', hover: '0 12px 32px #1118271f, 0 3px 8px #11182714' },
    flat:     { border: 'transparent',   shadow: 'none',                                    hover: 'none' },
  }[t.card_style] ?? { border: 'var(--border)', shadow: 'none', hover: 'none' };
  const custom = (bg: string, fg: string, dbg: string, dfg: string) => ({ bg: safeColor(bg, dbg), fg: safeColor(fg, dfg) });
  const badge = {
    light:  { bg: surface, fg: text },
    accent: { bg: accent,  fg: onAccent },
    dark:   { bg: '#111827', fg: '#ffffff' },
    custom: custom(t.badge_bg, t.badge_fg, '#ffffff', '#111827'),
  }[t.badge_style] ?? { bg: surface, fg: text };
  const footer = {
    light:  { bg: surface,   fg: `color-mix(in srgb, ${text} 60%, ${surface})` },
    dark:   { bg: '#111827', fg: '#9ca3af' },
    accent: { bg: accent,    fg: onAccent },
    custom: custom(t.footer_bg, t.footer_fg, '#111827', '#e5e7eb'),
  }[t.footer_style] ?? { bg: surface, fg: text };
  const announce = {
    accent: { bg: accent,    fg: onAccent },
    dark:   { bg: '#111827', fg: '#ffffff' },
    light:  { bg: `color-mix(in srgb, ${accent} 10%, ${surface})`, fg: text },
    custom: custom(t.announce_bg, t.announce_fg, '#111827', '#ffffff'),
  }[t.announcement_style] ?? { bg: accent, fg: onAccent };
  // Nav: the light bar keeps the accent-coloured logo and a hairline border.
  const nav = {
    light:  { bg: surface, fg: text,     logo: accent,   border: 'var(--border)' },
    accent: { bg: accent,  fg: onAccent, logo: onAccent, border: 'transparent' },
    custom: (() => { const c = custom(t.nav_bg, t.nav_fg, '#111827', '#ffffff'); return { ...c, logo: c.fg, border: 'transparent' }; })(),
  }[t.nav_style] ?? { bg: surface, fg: text, logo: accent, border: 'var(--border)' };
  const hero = t.hero_style === 'custom'
    ? custom(t.hero_bg, t.hero_fg, '#eef2ff', '#111827')
    : t.hero_style === 'accent' ? { bg: accent, fg: onAccent } : { bg: surface, fg: text };
  const fonts = themeFonts(t);
  const badgeAt = {
    'top-left':    ['10px', '10px', 'auto', 'auto'],
    'top-right':   ['10px', 'auto', '10px', 'auto'],
    'bottom-left': ['auto', '10px', 'auto', '10px'],
  }[t.badge_position] ?? ['10px', '10px', 'auto', 'auto'];
  const chip = {
    outline: { bg: 'transparent', fg: 'currentColor', border: 'currentColor' },
    filled:  { bg: accent, fg: onAccent, border: accent },
    soft:    { bg: `color-mix(in srgb, ${accent} 12%, ${surface})`, fg: text, border: 'transparent' },
  }[t.chip_style] ?? { bg: 'transparent', fg: 'currentColor', border: 'currentColor' };
  const priceColor = t.price_color === 'accent' ? accent
    : t.price_color === 'custom' ? safeColor(t.price_hex, text) : text;

  const vars: Record<string, string> = {
    '--accent':          accent,
    '--on-accent':       onAccent,
    '--bg':              bg,
    '--surface':         surface,
    '--text':            text,
    '--text-muted':      `color-mix(in srgb, ${text} 60%, ${surface})`,
    '--border':          `color-mix(in srgb, ${text} 11%, ${surface})`,
    '--surface-sunken':  `color-mix(in srgb, ${text} 4%, ${surface})`,
    '--font':            FONTS[fonts.body].stack,
    '--font-body':       FONTS[fonts.body].stack,
    '--font-heading':    FONTS[fonts.heading].stack,
    '--content-max':     PAGE_WIDTHS[t.page_width]?.css ?? '1360px',
    '--side-pad':        SIDE_PADDING[t.side_padding] ?? SIDE_PADDING.normal,
    '--gap':             compact ? '12px' : '20px',
    '--section-pad':     compact ? '18px' : '28px',
    '--btn-radius':      BTN_RADIUS[t.button_shape] ?? BTN_RADIUS.pill,
    '--logo-h':          `${Math.min(72, Math.max(16, Number(t.logo_height) || 32))}px`,
    '--radius-card':     `${Math.min(24, Math.max(0, Number(t.card_radius) || 0))}px`,
    '--card-border':     card.border,
    '--card-shadow':     card.shadow,
    '--card-shadow-hover': t.hover_effect ? card.hover : card.shadow,
    '--card-lift':       t.hover_effect ? '-3px' : '0px',
    '--img-zoom':        t.hover_effect ? '1.04' : '1',
    '--img-ratio':       RATIOS[t.image_ratio] ?? RATIOS.square,
    '--img-fit':         t.image_fit === 'contain' ? 'contain' : 'cover',
    '--img-pad':         t.image_fit === 'contain' ? '14px' : '0px',
    '--card-pad':        compact ? '10px 12px 12px' : '14px 16px 16px',
    '--title-lines':     String([1, 2, 3].includes(t.title_lines) ? t.title_lines : 2),
    '--card-align':      t.text_align === 'center' ? 'center' : 'left',
    '--card-justify':    t.text_align === 'center' ? 'center' : 'flex-start',
    '--footer-justify':  t.text_align === 'center' ? 'center' : 'space-between',
    '--price-color':     priceColor,
    '--nav-bg':          nav.bg,
    '--nav-fg':          nav.fg,
    '--nav-logo':        nav.logo,
    '--nav-border':      nav.border,
    '--hero-bg':         hero.bg,
    '--hero-fg':         hero.fg,
    '--badge-bg':        badge.bg,
    '--badge-fg':        badge.fg,
    '--footer-bg':       footer.bg,
    '--footer-fg':       footer.fg,
    '--announce-bg':     announce.bg,
    '--announce-fg':     announce.fg,
    '--badge-top':       badgeAt[0],
    '--badge-left':      badgeAt[1],
    '--badge-right':     badgeAt[2],
    '--badge-bottom':    badgeAt[3],
    '--in-stock':        safeColor(t.in_stock, '#15803d'),
    '--low-stock':       safeColor(t.low_stock, '#b45309'),
    '--sold-out':        safeColor(t.sold_out, '#b91c1c'),
    '--eyebrow-case':    t.eyebrow_case === 'none' ? 'none' : 'uppercase',
    '--chip-bg':         chip.bg,
    '--chip-fg':         chip.fg,
    '--chip-border':     chip.border,
    '--filter-bar-bg':   t.filter_bar_bg ? safeColor(t.filter_bar_bg, surface) : surface,
  };
  // Native controls (checkboxes, selects, scrollbars) follow the page's lightness.
  vars['color-scheme'] = isDark(bg) ? 'dark' : 'light';
  return Object.entries(vars).map(([k, v]) => `${k}:${v}`).join(';');
}
