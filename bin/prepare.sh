#!/usr/bin/env bash
# Create or reset a model workspace to a clean copy of workspace-template/.
# Usage: bin/prepare.sh [--ws N]      (default workspace: workspaces/ws1)
set -euo pipefail
if [[ "${1:-}" == "--ws" ]]; then BENCH_WS="${2:?usage: bin/prepare.sh [--ws N]}"; fi
source "$(dirname "$0")/common.sh"

reset_workspace
echo "Workspace ready: $BENCH_WORKSPACE"
echo "Open this folder as a separate project in your AI coding tool, start a NEW chat, choose the model and paste the prompt from README.md."
