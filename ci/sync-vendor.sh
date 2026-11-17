#!/bin/bash
# Copies the parts of Couchdogs the store needs to check and label apps: the
# base image folder and the runner's recipe parser, size parser and hashing
# module. CI checks every recipe with the runner's own rules and computes the
# same couchdogs.source label the runner compares, so vendor/ must be the
# runner's code, not a copy that drifts (ADR 0030).
#
# It reads the commit through `git archive`, so a dirty checkout can never
# leak uncommitted files into vendor/.
#
# Usage: ci/sync-vendor.sh <couchdogs checkout> <commit>
set -euo pipefail

usage() {
    echo "usage: $0 <couchdogs checkout> <commit>" >&2
    exit 2
}

if [[ $# != 2 ]]; then
    usage
fi

repo=$1
commit=$2

if [[ ! -d $repo/.git ]]; then
    echo "couchdogs: $repo is not a git checkout" >&2
    exit 1
fi
if ! sha=$(git -C "$repo" rev-parse --verify --quiet "$commit^{commit}"); then
    echo "couchdogs: $repo has no commit $commit" >&2
    exit 1
fi

root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git -C "$repo" archive "$sha" \
    stack/images/base stack/runner/recipes.py stack/runner/sizes.py stack/runner/catalogue.py \
    | tar -x -C "$work"

rm -rf "$root/vendor"
mkdir -p "$root/vendor"
cp -a "$work/stack/images/base" "$root/vendor/base"
rm -rf "$root/vendor/base/__pycache__"
for module in recipes sizes catalogue; do
    install -m 0644 "$work/stack/runner/$module.py" "$root/vendor/$module.py"
done

# SOURCES holds one "sha256  path" line per vendored file (relative to the
# repo root), sorted, so check_vendor.py can name exactly what changed.
(
    cd "$root"
    find vendor -type f ! -name SOURCES -print0 | LC_ALL=C sort -z | xargs -0 sha256sum
) > "$root/vendor/SOURCES"
printf '%s\n' "$sha" > "$root/BASE_REF"

echo "vendored $(wc -l < "$root/vendor/SOURCES") files from Couchdogs $sha"
