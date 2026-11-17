#!/bin/bash
# Publishes the index artifact: push, sign the pushed digest, then tag latest.
#
# The order is the point. Pushing latest first would show every host an
# unsigned index for as long as signing takes, and a failed signature would
# leave latest unsigned for good: the next run's compare would see an identical
# artifact and never repair it. So the artifact goes up under a run-unique tag,
# the digest comes back from oras itself (never re-resolved from a tag, which
# could have moved), it is signed, and only then does latest point at it.
#
# The run tag stays behind as a record of which run pushed what.
#
# Usage: ci/publish-index.sh <image> <folder> <key> <signing config>
set -euo pipefail

if [[ $# != 4 ]]; then
    echo "usage: $0 <image> <folder> <key> <signing config>" >&2
    exit 2
fi

image=$1
folder=$2
key=$3
config=$4
artifact_type=application/vnd.couchdogs.store.index.v1

# A throwaway registry on 127.0.0.1, used to check this by hand, has no TLS.
oras_flags=()
cosign_flags=()
case $image in
    localhost:* | 127.0.0.1:*)
        oras_flags=(--plain-http)
        cosign_flags=(--allow-insecure-registry)
        ;;
esac

cd "$folder"
# Pushed from inside the folder so each layer's title annotation is the bare
# file name the runner looks for (index.json, icons.tar.gz, build-<id>.tar.gz).
args=(index.json:"${artifact_type}+json"
      icons.tar.gz:application/vnd.couchdogs.store.icons.v1.tar+gzip)
for file in build-*.tar.gz; do
    [[ -e $file ]] || continue
    args+=("$file:application/vnd.couchdogs.store.build.v1.tar+gzip")
done
if [[ ! -f index.json || ! -f icons.tar.gz ]]; then
    echo "publish: $folder does not hold an index and its icons" >&2
    exit 1
fi

tag="run-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}"
pushed=$(oras push "${oras_flags[@]}" --format json --artifact-type "$artifact_type" \
    "$image:$tag" "${args[@]}")
# oras v1.3.6 prints one field per line ("digest": "sha256:..."), and the
# workflow pins that version.
digest=$(printf '%s\n' "$pushed" | sed -n 's/.*"digest": "\(sha256:[0-9a-f]\{64\}\)".*/\1/p' | head -n 1)
if [[ ! $digest =~ ^sha256:[0-9a-f]{64}$ ]]; then
    echo "publish: oras push reported no digest:" >&2
    printf '%s\n' "$pushed" >&2
    exit 1
fi

cosign sign --yes --key "$key" --signing-config "$config" "${cosign_flags[@]}" "$image@$digest"
oras tag "${oras_flags[@]}" "$image@$digest" latest
echo "publish: signed $image@$digest, latest now points at it"
