#!/usr/bin/env bash
# Publishes on GitHub, with its tag, each release that main has and that is newer than the last one published.
# The versions come from the merges of the release/x.y.z branches.
set -euo pipefail

is_newer() { [ "$1" != "$2" ] && [ "$(printf '%s\n' "$1" "$2" | sort -V | tail -1)" = "$1" ]; }

LAST=$(gh release list --limit 1000 --exclude-drafts --json tagName --jq '.[].tagName' |
  grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1 || true)
echo "Last published: ${LAST:-none}"

while read -r COMMIT VERSION; do
  is_newer "$VERSION" "${LAST:-0.0.0}" || continue
  if ! gh release create "$VERSION" --target "$COMMIT" --title "$VERSION" --latest \
    --generate-notes ${LAST:+--notes-start-tag "$LAST"}; then
    # GitHub refuses the older versions whose workflows are not the ones of now. They shouldn't hold the next ones
    echo "::warning::Publish $VERSION by hand: $GITHUB_SERVER_URL/$GITHUB_REPOSITORY/releases/new?tag=$VERSION&target=$COMMIT&title=$VERSION"
    continue
  fi
  LAST=$VERSION
  PUBLISHED=$VERSION
done < <(git log --first-parent --merges --reverse --format='%H %s' |
  sed -nE 's#^([0-9a-f]+) .*/release/([0-9]+\.[0-9]+\.[0-9]+)$#\1 \2#p')

echo "Newest published now: ${PUBLISHED:-none}"
echo "version=${PUBLISHED:-}" >> "${GITHUB_OUTPUT:-/dev/null}"
