#!/bin/bash
# Fetches the published index into a folder, and verifies its signature first.
#
# Exit 0 with an empty folder means "there is no index to build on": either
# nothing is published yet (the first run) or what is published does not verify
# with the public key. Both lead to publishing a fresh index, and to rebuilding
# every app rather than reusing digests nobody can vouch for. Any other failure
# (auth, network, a registry error) exits non-zero: a broken fetch is not the
# same thing as an empty store, and pretending it is would hide a token or
# permission problem.
#
# Usage: ci/fetch-index.sh <image> <folder> [public key]
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
    echo "usage: $0 <image> <folder> [public key]" >&2
    exit 2
fi

image=$1
folder=$2
root=$(cd "$(dirname "$0")/.." && pwd)
pub=${3:-$root/ci/store.pub}

# A missing tool must not read as "nothing published": check before anything
# else, so a broken job fails instead of silently rebuilding the store.
for tool in oras cosign; do
    if ! command -v "$tool" > /dev/null; then
        echo "fetch: $tool is not on PATH" >&2
        exit 1
    fi
done

# A throwaway registry on 127.0.0.1, used to check this by hand, has no TLS.
# Everything else stays https with cosign's default certificate checks.
oras_flags=()
cosign_flags=(--insecure-ignore-tlog=true)
case $image in
    localhost:* | 127.0.0.1:*)
        oras_flags=(--plain-http)
        cosign_flags+=(--allow-insecure-registry)
        ;;
esac

mkdir -p "$folder"
# Resolve the tag once, then verify and pull that digest. Never pull or verify
# the tag again: if `latest` moved between two reads, the files would belong to
# one digest while the signature vouched for another. A digest cannot move.
if ! digest=$(oras resolve "${oras_flags[@]}" "$image:latest" 2> "$folder/.error"); then
    if grep -qiE ': not found|MANIFEST_UNKNOWN|NAME_UNKNOWN' "$folder/.error"; then
        echo "fetch: nothing published at $image:latest yet"
        find "$folder" -mindepth 1 -delete
        exit 0
    fi
    echo "fetch: cannot read $image:latest, and this is not a missing package:" >&2
    cat "$folder/.error" >&2
    find "$folder" -mindepth 1 -delete
    exit 1
fi
rm -f "$folder/.error"
if [[ ! $digest =~ ^sha256:[0-9a-f]{64}$ ]]; then
    echo "fetch: oras resolve returned no digest for $image:latest: $digest" >&2
    find "$folder" -mindepth 1 -delete
    exit 1
fi

# Verify before downloading any layer, so an unsigned or forged artifact is
# never written to the folder the plan and index jobs read.
if ! cosign verify --key "$pub" "${cosign_flags[@]}" "$image@$digest" > "$folder/.verify" 2>&1; then
    echo "fetch: the published index does not verify with $pub: publishing a fresh one"
    find "$folder" -mindepth 1 -delete
    exit 0
fi
find "$folder" -mindepth 1 -delete

oras pull "${oras_flags[@]}" --no-tty -o "$folder" "$image@$digest"
echo "fetch: using the signed index $image@$digest"
