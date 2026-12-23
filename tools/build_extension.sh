#!/usr/bin/env bash
# Builds docs/grounded-cv.mcpb, the file Claude Desktop installs with a double-click. Needs Node.js.
set -euo pipefail
cd "$(dirname "$0")/.."
package=$(mktemp -d)
trap 'rm -rf "$package"' EXIT
cp -R extension/. src examples pyproject.toml uv.lock README.md LICENSE.md "$package/"
find "$package" -name __pycache__ -prune -exec rm -rf {} +
npx --yes @anthropic-ai/mcpb@2.1.2 validate "$package/manifest.json"
npx --yes @anthropic-ai/mcpb@2.1.2 pack "$package" docs/grounded-cv.mcpb
