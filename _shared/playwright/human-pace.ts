/**
 * human-pace — make a recorded Playwright walkthrough move at a human speed.
 *
 * Every browser action (goto, click, fill, press, check, select, hover, drag, upload …) is
 * followed by a pause of 1–2 s, so a reviewer watching the video sees each step land before
 * the next one starts. Timeouts and assertions are untouched (this is NOT `slowMo`, which
 * stretches every protocol call and makes loading states look slower than they are).
 *
 * The harness normally does not need this file: `record.sh` + `human-pace-preload.cjs` pace ANY spec
 * without changes. Use this fixture only for a committed spec that must stay paced when run outside
 * the recorder. No imports: copy it into the repo's e2e helpers. Works with any Playwright version.
 *
 *   import { test as base, expect } from '@playwright/test';
 *   import { withHumanPace } from './helpers/human-pace';
 *   const test = withHumanPace(base);          // paced whenever the project records video
 *
 * or, inside a test:  const paced = humanPace(page);  await paced.getByRole('button').click();
 *
 * Switches: HUMAN_PACE=1 forces pacing on (no video needed), HUMAN_PACE=0 forces it off,
 * HUMAN_PACE_MIN_MS / HUMAN_PACE_MAX_MS change the window (default 1000–2000).
 */

export interface HumanPaceOptions {
  /** Shortest pause after an action, ms. Default 1000. */
  minMs?: number;
  /** Longest pause after an action, ms. Default 2000. */
  maxMs?: number;
  /** Force pacing on or off; otherwise HUMAN_PACE env, then "video is being recorded". */
  enabled?: boolean;
}

const ACTIONS: ReadonlySet<string> = new Set([
  'goto', 'goBack', 'goForward', 'reload',
  'click', 'dblclick', 'tap', 'hover', 'focus', 'blur',
  'fill', 'clear', 'type', 'pressSequentially', 'press',
  'check', 'uncheck', 'setChecked', 'selectOption', 'selectText',
  'dragTo', 'dragAndDrop', 'setInputFiles', 'scrollIntoViewIfNeeded',
]);

/** Objects whose returned children (locators, frames) must stay paced. */
const PACED_TYPES: ReadonlySet<string> = new Set(['Page', 'Frame', 'Locator', 'FrameLocator']);

interface Waiter { waitForTimeout(ms: number): Promise<void> }

function envFlag(name: string): boolean | undefined {
  const raw = process.env[name];
  if (raw === undefined || raw === '') return undefined;
  return !/^(0|false|off|no)$/i.test(raw.trim());
}

function envNumber(name: string, fallback: number): number {
  const n = Number(process.env[name]);
  return Number.isFinite(n) && n >= 0 ? n : fallback;
}

export function pauseMs(opts: HumanPaceOptions = {}): number {
  const min = opts.minMs ?? envNumber('HUMAN_PACE_MIN_MS', 1000);
  const max = Math.max(min, opts.maxMs ?? envNumber('HUMAN_PACE_MAX_MS', 2000));
  return Math.round(min + Math.random() * (max - min));
}

/** One human-length pause; use between hand-driven steps that are not page actions. */
export async function humanPause(page: Waiter, opts: HumanPaceOptions = {}): Promise<void> {
  await page.waitForTimeout(pauseMs(opts));
}

/** True when the project is recording video (`--video=on`, `on-first-retry`, `retain-on-failure`, …). */
export function videoEnabled(video: unknown): boolean {
  if (!video) return false;
  if (typeof video === 'string') return video !== 'off';
  if (typeof video === 'object' && video !== null && 'mode' in video) {
    return (video as { mode?: string }).mode !== 'off';
  }
  return false;
}

/**
 * Wrap a Page (or Frame / Locator) so every action is followed by a 1–2 s pause.
 * Locators and frames created from the wrapped object are wrapped too.
 */
export function humanPace<T extends object>(page: T, opts: HumanPaceOptions = {}): T {
  const enabled = opts.enabled ?? envFlag('HUMAN_PACE') ?? true;
  if (!enabled) return page;
  const waiter = page as unknown as Waiter;
  const cache = new WeakMap<object, object>();

  const wrap = <U extends object>(target: U): U => {
    const hit = cache.get(target);
    if (hit) return hit as U;
    const proxy = new Proxy(target, {
      get(obj, prop, receiver) {
        const value = Reflect.get(obj, prop, receiver);
        if (typeof value !== 'function' || typeof prop === 'symbol' || prop === 'constructor') return value;
        const name = prop;
        return function (this: unknown, ...args: unknown[]) {
          const result = value.apply(obj, args);
          if (ACTIONS.has(name) && result && typeof (result as Promise<unknown>).then === 'function') {
            return (result as Promise<unknown>).then(async (v) => {
              await waiter.waitForTimeout(pauseMs(opts));
              return v;
            });
          }
          return maybeWrap(result);
        };
      },
    });
    cache.set(target, proxy);
    return proxy;
  };

  const maybeWrap = (value: unknown): unknown => {
    if (value && typeof value === 'object') {
      const ctor = (value as { constructor?: { name?: string } }).constructor?.name;
      if (ctor && PACED_TYPES.has(ctor)) return wrap(value as object);
    }
    return value;
  };

  return wrap(page);
}

interface ExtendableTest {
  extend(fixtures: Record<string, unknown>): unknown;
}

/**
 * `const test = withHumanPace(base)` — the `page` fixture is paced whenever the project records
 * video, or always with `HUMAN_PACE=1`. Pass `{ enabled: true }` to pace every run.
 */
export function withHumanPace<T extends ExtendableTest>(base: T, opts: HumanPaceOptions = {}): T {
  return base.extend({
    page: async (
      { page }: { page: object },
      use: (p: object) => Promise<void>,
      testInfo: { project: { use: { video?: unknown } } },
    ) => {
      const enabled = opts.enabled ?? envFlag('HUMAN_PACE') ?? videoEnabled(testInfo.project.use.video);
      await use(humanPace(page, { ...opts, enabled }));
    },
  }) as T;
}
