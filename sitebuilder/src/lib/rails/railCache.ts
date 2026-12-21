// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * In-memory cache for product rail results: fresh for `ttl`, then served stale
 * while one refresh runs in the background (stale-while-revalidate), dropped
 * after `maxStale`. Failures are not cached; a stale value outlives a failed refresh.
 * Rail requests carry no shopper context, so entries are safe to share.
 */
export interface CacheOptions { ttl: number; maxStale: number; maxEntries: number; now?: () => number }

interface Entry<T> { value: T; at: number; refreshing?: Promise<T | null> }

export class SwrCache<T> {
  private entries = new Map<string, Entry<T>>();
  constructor(private o: CacheOptions) {}

  private now() { return (this.o.now ?? Date.now)(); }

  /** Cached value, or the fetch's result (null on failure; nothing is cached then). */
  async get(key: string, fetcher: () => Promise<T>): Promise<T | null> {
    const e = this.entries.get(key);
    const age = e ? this.now() - e.at : Infinity;
    if (e && age < this.o.ttl) return e.value;
    if (e && age < this.o.ttl + this.o.maxStale) {
      if (!e.refreshing) e.refreshing = this.load(key, fetcher).finally(() => { e.refreshing = undefined; });
      return e.value;
    }
    return this.load(key, fetcher);
  }

  private async load(key: string, fetcher: () => Promise<T>): Promise<T | null> {
    try {
      const value = await fetcher();
      this.entries.delete(key);                        // re-insert: Map order = least recently set first
      this.entries.set(key, { value, at: this.now() });
      while (this.entries.size > this.o.maxEntries) this.entries.delete(this.entries.keys().next().value!);
      return value;
    } catch {
      return null;
    }
  }

  clear() { this.entries.clear(); }
}
