// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0
/**
 * A custom CSS editor's state: edit source, compile on the backend after a
 * pause, show problems, and put the compiled CSS on the draft so the canvas
 * shows it. Saving recompiles on the backend anyway; `compiled` here is preview
 * only. Used for the page's CSS and for its product page's CSS.
 */
import { writable } from 'svelte/store';
import { previewCss, CssProblemsError, type CssProblem } from '../repository/siteCssRepository.js';
import type { CustomCss } from '../styles/customCss.js';

export type CssStatus = 'idle' | 'compiling' | 'ok' | 'error';

const DEBOUNCE_MS = 500;
export const EMPTY_CSS: CustomCss = { lang: 'css', source: '', compiled: '', hash: '' };

/** read: the CSS on the draft now; write: replace it. */
export function cssEditor(read: () => CustomCss | null | undefined, write: (css: CustomCss) => void) {
  const status = writable<CssStatus>('idle');
  const problems = writable<CssProblem[]>([]);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let latest = 0;
  const current = (): CustomCss => read() ?? EMPTY_CSS;

  /** Drop any pending or in-flight compile: its result belongs to an older draft. */
  function invalidate(): void { clearTimeout(timer); latest++; }
  function reset(): void { invalidate(); problems.set([]); status.set('idle'); }

  /** Update source or language; compiles after a short pause. */
  function edit(patch: Partial<Pick<CustomCss, 'lang' | 'source'>>): void {
    write({ ...current(), ...patch });
    invalidate();
    timer = setTimeout(compileNow, DEBOUNCE_MS);
  }

  async function compileNow(): Promise<void> {
    const css = current();
    const run = ++latest;
    /** The draft still has the source and language this compile was for, and nothing newer started. */
    const stillFor = () => {
      const now = current();
      return run === latest && now.source === css.source && now.lang === css.lang;
    };
    if (!css.source.trim()) {
      write({ ...css, compiled: '', hash: '' });
      problems.set([]); status.set('idle');
      return;
    }
    status.set('compiling');
    try {
      const out = await previewCss(css.source, css.lang, 'page');
      if (!stillFor()) return;                          // edited, or another page opened, meanwhile
      write({ ...current(), compiled: out.compiled, hash: out.hash });
      problems.set([]); status.set('ok');
    } catch (e) {
      if (!stillFor()) return;
      problems.set(e instanceof CssProblemsError ? e.problems
        : [{ line: 0, column: 0, message: e instanceof Error ? e.message : String(e) }]);
      status.set('error');                              // the canvas keeps the last good CSS
    }
  }

  return { status, problems, edit, compileNow, reset };
}
