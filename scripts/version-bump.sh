#!/usr/bin/env bash
set -euo pipefail

# Writes VERSION, which cyrius.cyml reads, and the bundles, whose heads carry it.
# The changelog's section for the version is yours to write: a release without one is refused.
NEW_VERSION="${1:?Usage: $0 <new-version>}"
[[ "$NEW_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$ ]] || { echo "not a version: $NEW_VERSION" >&2; exit 2; }

cd "$(dirname "$0")/.."
echo "$NEW_VERSION" > VERSION
cyrius distlib --all > /dev/null 2>&1 || true     # exits 1 for the bridges, which need the core: see cyrius.cyml
cyrius distlib --check > /dev/null 2>&1 || { echo "the bundles are not current" >&2; exit 1; }
echo "Bumped to $NEW_VERSION"
