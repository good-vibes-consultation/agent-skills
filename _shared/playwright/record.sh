#!/usr/bin/env bash
# record.sh — the only way to record a Playwright walkthrough video: human pacing is forced on.
#   <skills root>/_shared/playwright/record.sh [playwright test args…]
# Runs `npx playwright test` with the human-pace preload in every worker: each action is followed
# by a 1–2 s pause, typing is character by character, and every browser context records a video
# into HUMAN_PACE_VIDEO_DIR (default test-results/human-pace-videos under the cwd; a project config
# that already records video keeps its own). The newest videos are listed when the run ends.
# Env knobs: HUMAN_PACE_MIN_MS, HUMAN_PACE_MAX_MS, HUMAN_PACE_TYPE_MS, HUMAN_PACE_VIDEO_DIR.
# Pass the same args and env (PLAYWRIGHT_BASE_URL …) you would pass to playwright itself.
set -euo pipefail
here="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
preload="$here/human-pace-preload.cjs"
export HUMAN_PACE="${HUMAN_PACE:-1}"
export NODE_OPTIONS="${NODE_OPTIONS:-} --require $preload"
export HUMAN_PACE_VIDEO_DIR="${HUMAN_PACE_VIDEO_DIR:-$PWD/test-results/human-pace-videos}"
mkdir -p "$HUMAN_PACE_VIDEO_DIR"
set +e
npx playwright test "$@"
status=$?
set -e
echo "human-pace: videos in $HUMAN_PACE_VIDEO_DIR" >&2
ls -t "$HUMAN_PACE_VIDEO_DIR"/*.webm 2>/dev/null | head -20 >&2 || true
exit $status
