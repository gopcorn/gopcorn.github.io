#!/usr/bin/env bash
# Build the whole site into public/: the current docs at the root, and each older version
# from data/versions.yaml under /vX.Y/, built from the git tag docs/vX.Y.
#
#   scripts/build.sh                      # for a look on your computer
#   scripts/build.sh https://example.org/ # with a base URL (the deploy workflow does this)
set -euo pipefail
cd "$(dirname "$0")/.."

base="${1:-}"
out="$PWD/public"
flags=(--gc --minify)

rm -rf "$out"
hugo "${flags[@]}" ${base:+--baseURL "$base"} -d "$out"

versions=$(sed -n '/^previous:/,$p' data/versions.yaml | grep -oE '"[0-9]+\.[0-9]+"' | tr -d '"' || true)
[ -n "$versions" ] || exit 0

work=$(mktemp -d)
trap 'git worktree prune; rm -rf "$work"' EXIT
for v in $versions; do
  tag="docs/v$v"
  git rev-parse -q --verify "refs/tags/$tag" >/dev/null || { echo "missing git tag $tag (fetch the tags, or make it)" >&2; exit 1; }
  git worktree add -q --detach "$work/$v" "$tag"
  # The old version gets today's switcher and version list, so every version shows the same menu.
  rm -rf "$work/$v/layouts" "$work/$v/data"
  cp -R layouts "$work/$v/layouts"
  cp -R data "$work/$v/data"
  (cd "$work/$v" && HUGO_PARAMS_VIEWING="$v" hugo "${flags[@]}" --baseURL "${base:-/}v$v/" -d "$out/v$v")
done
