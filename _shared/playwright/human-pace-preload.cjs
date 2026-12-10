/**
 * human-pace preload — pace EVERY Playwright action at human speed, with no change to the spec.
 *
 * Loaded into the Playwright worker with `NODE_OPTIONS=--require <this file>` (record.sh does it),
 * it patches playwright-core's client classes so each goto / click / fill / press / check / select /
 * hover / drag / upload / keyboard / mouse action is followed by a 1–2 s pause, and `fill` types the
 * value character by character like a person. Timeouts, assertions and waits are untouched.
 *
 *   HUMAN_PACE=0              disable (the default is on once this file is loaded)
 *   HUMAN_PACE_MIN_MS / _MAX_MS   pause window after an action (default 1000–2000)
 *   HUMAN_PACE_TYPE_MS        delay between typed characters for fill (default 60; 0 = instant fill)
 *   HUMAN_PACE_VIDEO_DIR      when set, every browser context records a video into this directory
 *                             (record.sh sets it), unless the project config already records one
 */
'use strict';

const flag = process.env.HUMAN_PACE;
if (flag !== undefined && /^(0|false|off|no)$/i.test(flag.trim())) return;

const num = (name, fallback) => { const n = Number(process.env[name]); return Number.isFinite(n) && n >= 0 ? n : fallback; };
const MIN = num('HUMAN_PACE_MIN_MS', 1000);
const MAX = Math.max(MIN, num('HUMAN_PACE_MAX_MS', 2000));
const TYPE_MS = num('HUMAN_PACE_TYPE_MS', 60);
const VIDEO_DIR = process.env.HUMAN_PACE_VIDEO_DIR || '';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const pause = () => sleep(Math.round(MIN + Math.random() * (MAX - MIN)));

const path = require('path');
function resolveCore(sub) {
  // playwright-core's "exports" hides lib/, so locate the package and require the file by absolute path.
  const paths = [process.cwd(), __dirname];
  try { paths.unshift(path.dirname(require.resolve('@playwright/test/package.json', { paths: [process.cwd()] }))); } catch (e) { /* not installed here */ }
  const pkg = require.resolve('playwright-core/package.json', { paths });
  return require(path.join(path.dirname(pkg), 'lib', 'client', `${sub}.js`));
}

function paced(proto, name) {
  const orig = proto[name];
  if (typeof orig !== 'function' || orig.__humanPaced) return;
  const wrapped = async function (...args) { const v = await orig.apply(this, args); await pause(); return v; };
  wrapped.__humanPaced = true;
  proto[name] = wrapped;
}

try {
  const { Frame } = resolveCore('frame');
  const { Page } = resolveCore('page');
  const { Keyboard, Mouse, Touchscreen } = resolveCore('input');
  const { Browser } = resolveCore('browser');

  if (VIDEO_DIR) {
    // Playwright's test CLI cannot turn video on from outside the config, so do it at context creation.
    const newContext = Browser.prototype.newContext;
    Browser.prototype.newContext = async function (options = {}) {
      if (!options.recordVideo) options = { ...options, recordVideo: { dir: VIDEO_DIR, size: options.viewport || undefined } };
      return newContext.call(this, options);
    };
  }

  // Every page.* and locator.* action ends up in Frame, so one patch there covers both without double pauses.
  const frameFill = Frame.prototype.fill;
  const frameType = Frame.prototype.type;
  if (TYPE_MS > 0 && typeof frameFill === 'function' && typeof frameType === 'function') {
    Frame.prototype.fill = async function (selector, value, options = {}) {
      if (typeof value === 'string' && value.length > 0 && value.length <= 120 && !/\n/.test(value)) {
        try {
          await frameFill.call(this, selector, '', options);
          return await frameType.call(this, selector, value, { ...options, delay: TYPE_MS });
        } catch (e) { /* a control that refuses typing (date, number) still gets the plain fill */ }
      }
      return frameFill.call(this, selector, value, options);
    };
  }
  ['goto', 'click', 'dblclick', 'dragAndDrop', 'tap', 'fill', 'focus', 'hover', 'selectOption',
    'setInputFiles', 'type', 'press', 'check', 'uncheck', 'setChecked'].forEach((n) => paced(Frame.prototype, n));
  ['goBack', 'goForward', 'reload'].forEach((n) => paced(Page.prototype, n));
  ['press', 'type', 'insertText'].forEach((n) => paced(Keyboard.prototype, n));
  ['click', 'dblclick', 'wheel'].forEach((n) => paced(Mouse.prototype, n));
  ['tap'].forEach((n) => paced(Touchscreen.prototype, n));
  if (!process.env.HUMAN_PACE_QUIET) process.stderr.write(`human-pace: every action pauses ${MIN}–${MAX} ms, fill types at ${TYPE_MS} ms/char${VIDEO_DIR ? `, videos → ${VIDEO_DIR}` : ''}\n`);
} catch (e) {
  process.stderr.write(`human-pace: could not patch playwright-core (${e && e.message}); the recording will run at machine speed\n`);
}
