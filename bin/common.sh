# Shared settings for bench scripts. Sourced, not executed.
# Workspace = the folder the tested model works in. It MUST be outside this repository,
# otherwise the model could read hidden tests and reference solutions in eval/.
#
# Override order: environment variable BENCH_WORKSPACE > file .bench.env > default
# (sibling folder "llm-bench-workspace" next to the repository).

BENCH_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -z "${BENCH_WORKSPACE:-}" && -f "$BENCH_ROOT/.bench.env" ]]; then
  # shellcheck disable=SC1091
  source "$BENCH_ROOT/.bench.env"
fi
BENCH_WORKSPACE="${BENCH_WORKSPACE:-$(dirname "$BENCH_ROOT")/llm-bench-workspace}"
TEMPLATE="$BENCH_ROOT/workspace-template"
RESULTS="$BENCH_ROOT/results"
PYTHON="${PYTHON:-python3}"

# Hidden folders created by editors / AI tools inside the workspace. They are kept on reset
# (they hold your chat history and settings) and never copied into results.
IDE_DIRS=(.ivol .vscode .idea .cursor .kilocode .roo .claude .continue .zed .git)

case "$BENCH_WORKSPACE" in
  "$BENCH_ROOT"|"$BENCH_ROOT"/*)
    echo "ERROR: BENCH_WORKSPACE ($BENCH_WORKSPACE) is inside the repository." >&2
    echo "The model would see hidden tests. Choose a folder outside $BENCH_ROOT." >&2
    exit 1 ;;
esac

rsync_excludes() {
  local args=()
  for d in "${IDE_DIRS[@]}"; do args+=(--exclude "/$d"); done
  printf '%s\n' "${args[@]}"
}

reset_workspace() {
  mkdir -p "$BENCH_WORKSPACE"
  local ex=()
  while IFS= read -r line; do ex+=("$line"); done < <(rsync_excludes)
  rsync -a --delete "${ex[@]}" "$TEMPLATE/" "$BENCH_WORKSPACE/"
  # Local History-style extensions keep snapshots of previous solutions — remove them
  rm -rf "$BENCH_WORKSPACE/.lh" "$BENCH_WORKSPACE/.history"
}
