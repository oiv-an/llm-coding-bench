#!/usr/bin/env bash
# Archive what the model produced, run hidden tests, update README leaderboard, reset workspace.
# Usage: bin/grade.sh <model-label>        e.g. bin/grade.sh deepseek-v4.1-flash
#        bin/grade.sh <model-label> --keep (do not reset the workspace afterwards)
set -euo pipefail
source "$(dirname "$0")/common.sh"

LABEL="${1:?usage: bin/grade.sh <model-label> [--keep]}"
KEEP="${2:-}"
LABEL="${LABEL//[^A-Za-z0-9._-]/_}"

if [[ ! -f "$BENCH_WORKSPACE/TASKS.md" ]]; then
  echo "ERROR: $BENCH_WORKSPACE does not look like a bench workspace (no TASKS.md). Run bin/prepare.sh first." >&2
  exit 1
fi

RUN="$RESULTS/$(date +%Y%m%d-%H%M%S)-$LABEL"
mkdir -p "$RUN"
ex=()
while IFS= read -r line; do ex+=("$line"); done < <(rsync_excludes)
rsync -a "${ex[@]}" --exclude .lh --exclude .history --exclude __pycache__ --exclude '*.pyc' \
  "$BENCH_WORKSPACE/" "$RUN/workspace/"
echo "Archived to $RUN/workspace"

"$PYTHON" "$BENCH_ROOT/eval/grader/grade.py" "$RUN/workspace" --out "$RUN" || echo "GRADER FAILED (see above)"
"$PYTHON" "$BENCH_ROOT/eval/grader/leaderboard.py"

if [[ "$KEEP" != "--keep" ]]; then
  reset_workspace
  echo "Workspace reset: $BENCH_WORKSPACE"
fi
echo
echo "Details: $RUN/GRADE.md"
