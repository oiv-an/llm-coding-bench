# Shared settings for bench scripts. Sourced, not executed.
# Workspace = the folder the tested model works in. Open ONLY that folder as a separate project
# in the AI tool (never the repository root): eval/ holds hidden tests and reference solutions.
#
# Workspace selection order:
#   1. BENCH_WS=N (set by --ws N in bin/prepare.sh / bin/grade.sh) -> workspaces/wsN inside the repo
#   2. environment variable BENCH_WORKSPACE
#   3. file .bench.env (may set BENCH_WS or BENCH_WORKSPACE)
#   4. default: workspaces/ws1
# workspaces/ is git-ignored; several wsN folders allow running several models in parallel.

BENCH_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -z "${BENCH_WS:-}" && -z "${BENCH_WORKSPACE:-}" && -f "$BENCH_ROOT/.bench.env" ]]; then
  # shellcheck disable=SC1091
  source "$BENCH_ROOT/.bench.env"
fi
WORKSPACES_DIR="$BENCH_ROOT/workspaces"
if [[ -n "${BENCH_WS:-}" ]]; then
  if [[ ! "$BENCH_WS" =~ ^[0-9]+$ ]]; then
    echo "ERROR: --ws expects a number, got '$BENCH_WS'" >&2
    exit 1
  fi
  BENCH_WORKSPACE="$WORKSPACES_DIR/ws$BENCH_WS"
fi
BENCH_WORKSPACE="${BENCH_WORKSPACE:-$WORKSPACES_DIR/ws1}"
TEMPLATE="$BENCH_ROOT/workspace-template"
RESULTS="$BENCH_ROOT/results"
PYTHON="${PYTHON:-python3}"

# Hidden folders created by editors / AI tools inside the workspace. They are kept on reset
# (they hold your chat history and settings) and never copied into results.
IDE_DIRS=(.ivol .vscode .idea .cursor .kilocode .roo .claude .continue .zed .git)

# Inside the repository only workspaces/<name> is allowed (git-ignored, opened as its own project).
case "$BENCH_WORKSPACE" in
  "$WORKSPACES_DIR"/?*) ;;
  "$BENCH_ROOT"|"$BENCH_ROOT"/*)
    echo "ERROR: BENCH_WORKSPACE ($BENCH_WORKSPACE) is inside the repository but not in workspaces/." >&2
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
  # Own empty git repo: git commands run by the model stop here and never see the bench repo
  if [[ ! -e "$BENCH_WORKSPACE/.git" ]]; then
    git -C "$BENCH_WORKSPACE" init -q 2>/dev/null || true
  fi
}
