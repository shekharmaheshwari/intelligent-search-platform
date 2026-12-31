// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * Money is an integer in the currency's minor unit (ISO 4217): cents for USD,
 * whole yen for JPY, fils for KWD. Mirrors backend/src/isp/models/money.py.
 */
const ZERO = new Set('BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF'.split(' '));
const THREE = new Set('BHD IQD JOD KWD LYD OMR TND'.split(' '));

/** Digits after the decimal point: 0 (JPY), 2 (USD; also unknown or empty) or 3 (KWD). */
export function exponent(currency: string): number {
  const c = (currency || '').toUpperCase();
  return ZERO.has(c) ? 0 : THREE.has(c) ? 3 : 2;
}

/** A minor-unit amount as text in its currency, e.g. 1500 JPY → "¥1,500", 1234 KWD → "KWD 1.234". */
export function formatMinor(minor: number, currency: string): string {
  const digits = exponent(currency);
  const amount = minor / 10 ** digits;
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency', currency: currency || 'USD', minimumFractionDigits: digits, maximumFractionDigits: digits,
    }).format(amount);
  } catch {
    return `${currency || '$'} ${amount.toFixed(digits)}`.trim();
  }
}
