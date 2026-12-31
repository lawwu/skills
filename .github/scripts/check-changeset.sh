#!/usr/bin/env bash
# Fail if the plugin changed since BASE and no changeset was added.
set -euo pipefail
base=$1
# plugin.json is left out because the release pull request changes it.
plugin=$(git diff --name-only "$base...HEAD" -- plugins ':!plugins/*/.claude-plugin/plugin.json')
added=$(git diff --name-only --diff-filter=A "$base...HEAD" -- '.changeset/*.md')
if [[ -n $plugin && -z $added ]]; then
  echo "::error::The plugin changed but there is no changeset. Run 'npx changeset' and commit the file it writes, or 'npx changeset --empty' if this needs no release."
  exit 1
fi
echo "ok"
