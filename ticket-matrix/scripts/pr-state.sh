#!/usr/bin/env bash
# Print one normalized PR state for a GitHub PR URL:
#   Draft | Open | Checks failing | Merged | Closed
# Exit 1 with a message on stderr if the PR cannot be read.
set -euo pipefail

url="${1:?usage: pr-state.sh <github pr url>}"

json=$(gh pr view "$url" --json state,isDraft,mergedAt,statusCheckRollup 2>&1) || {
  echo "pr-state: cannot read $url: $json" >&2
  exit 1
}

state=$(printf '%s' "$json" | jq -r '.state')
draft=$(printf '%s' "$json" | jq -r '.isDraft')
failing=$(printf '%s' "$json" | jq -r '[.statusCheckRollup[]? | select(.conclusion=="FAILURE" or .conclusion=="TIMED_OUT" or .conclusion=="CANCELLED")] | length')

case "$state" in
  MERGED) echo "Merged" ;;
  CLOSED) echo "Closed" ;;
  OPEN)
    if [ "$draft" = "true" ]; then echo "Draft"
    elif [ "$failing" -gt 0 ]; then echo "Checks failing"
    else echo "Open"; fi ;;
  *) echo "pr-state: unknown state '$state' for $url" >&2; exit 1 ;;
esac
