#!/usr/bin/env bash
# Archive what the model produced, run hidden tests, update README leaderboard, reset workspace.
# Usage: bin/grade.sh <model-label> [--ws N] [--keep]
#        e.g. bin/grade.sh deepseek-v4.1-flash --ws 2
#        --ws N  grade workspaces/wsN (default: ws1 / .bench.env)
#        --keep  do not reset the workspace afterwards
# Grade one workspace at a time: parallel grading can trip task 08 time limits.
set -euo pipefail

LABEL=""
KEEP=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --keep) KEEP="--keep"; shift ;;
    --ws) BENCH_WS="${2:?--ws needs a number}"; shift 2 ;;
    *) LABEL="$1"; shift ;;
  esac
done
: "${LABEL:?usage: bin/grade.sh <model-label> [--ws N] [--keep]}"
LABEL="${LABEL//[^A-Za-z0-9._-]/_}"
source "$(dirname "$0")/common.sh"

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
"$PYTHON" "$BENCH_ROOT/eval/grader/render_image.py" --highlight "$LABEL" || echo "render_image skipped"

if [[ "$KEEP" != "--keep" ]]; then
  reset_workspace
  echo "Workspace reset: $BENCH_WORKSPACE"
fi
echo
echo "Details: $RUN/GRADE.md"
