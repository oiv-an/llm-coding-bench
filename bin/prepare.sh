#!/usr/bin/env bash
# Create or reset the model workspace to a clean copy of workspace-template/.
# Usage: bin/prepare.sh
set -euo pipefail
source "$(dirname "$0")/common.sh"

reset_workspace
echo "Workspace ready: $BENCH_WORKSPACE"
echo "Open this folder in your AI coding tool, start a NEW chat, choose the model and paste the prompt from README.md."
