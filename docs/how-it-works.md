# How the store works

For people changing the store's CI or its files. Adding an app needs only the
README's [Add or change an app](../README.md#add-or-change-an-app).

On a merge to `main`, CI builds the apps whose files changed, pushes each image
to `ghcr.io/citizenjc/couchdogs-app-<id>`, signs it, and publishes one signed
index at `ghcr.io/citizenjc/couchdogs-store-index` (tag `latest`). The runner
fetches that index, verifies the signature, and installs an app by pulling the
image digest the index names. Nothing is built on the host except the apps
marked `redistribute: false`. The design and the reasons are in Couchdogs'
[ADR 0030](https://github.com/citizenjc/couchdogs/blob/main/docs/decisions/0030-store-from-a-signed-companion-repo.md).

## What lives where

| Path | What |
|---|---|
| `apps/<id>/recipe.yaml` | What the runner needs to start the app: title, image, memory limit, devices, mounts, store card |
| `apps/<id>/image/` | The Dockerfile and the files it copies: `FROM couchdogs-base:local` |
| `apps/<id>/<icon>` | The app's icon, named by the recipe's `icon:` |
| `apps/<id>/tests/` | Optional pytest tests for the app's own scripts |
| `vendor/` | Couchdogs' base image folder and its `recipes.py`, `sizes.py`, `catalogue.py`, at the commit in `BASE_REF` |
| `vendor/SOURCES` | One `sha256  path` line per vendored file: CI fails when one changes here |
| `ci/` | The scripts CI runs (see below) |
| `BASE_REF` | The Couchdogs commit `vendor/` was copied from |

`vendor/` is not ours to edit. A change to the parser, the base image or the
hashing belongs in Couchdogs; then run `ci/sync-vendor.sh <couchdogs checkout>
<commit>` here, which also rewrites `BASE_REF` and `vendor/SOURCES`.

## Why some apps are built on the host

`store.redistribute: false` means the app's licence may not allow publishing
its image. Plex HTPC, Spotify and Steam are marked so: their images never
leave a household's own machine, and the index carries the build folder
(`build-<id>.tar.gz`) instead of an image digest. The runner builds such an
app on the host from that folder, on the host's own base image, and compares
its `couchdogs.source` label the same way it compares a pulled image's.

CI still builds a changed host app on every pull request, and every host app on
the weekly and manual runs, with the same docker builder the host uses, then
discards it: it is never pushed, uploaded, or written into the index. That is
what makes a host-only failure like an extra-data Flatpak fail the run instead
of a household's install. A merge to `main` does not build these apps; the host
builds them at install time, as before.

## The published artifact

One OCI artifact at `ghcr.io/citizenjc/couchdogs-store-index:latest`, type
`application/vnd.couchdogs.store.index.v1`, three kinds of layer (each carries
the `org.opencontainers.image.title` annotation the runner looks for):

| Layer | Media type | Holds |
|---|---|---|
| `index.json` | `application/vnd.couchdogs.store.index.v1+json` | `{"version": 1, "serial": <run number>, "base_ref": <commit>, "apps": [{"id", "recipe", "icon", "redistribute", "source", "image", "size"}]}` |
| `icons.tar.gz` | `application/vnd.couchdogs.store.icons.v1.tar+gzip` | `<id>/<icon file>` |
| `build-<id>.tar.gz` | `application/vnd.couchdogs.store.build.v1.tar+gzip` | For `redistribute: false` apps only: the app's image folder, every member under `<id>/`, as the build context the host builds from |

`image` and `size` are null exactly when `redistribute` is false. The artifact
manifest is signed with the repo's cosign key; so is every app image. `latest`
only ever points at a signed manifest, and the run tag a push landed under
stays behind as a record of which run published it.

## How the CI decides what to build

Every image is labelled `couchdogs.source=<sha256>`, a hash of the base folder
and the app's image folder (`ci/source.py`, on Couchdogs' own
`catalogue.hash_folders`). The index carries the same number per app.

- The `plan` job compares each app's hash with the last index's. An unchanged
  app is not rebuilt: the new index repeats its image digest and size.
- A pull request also plans every changed `redistribute: false` app
  (`--include-host`), so the `build` job proves it builds with the docker
  driver the host uses. Those builds are discarded: no push, no artifact, no
  index entry. A merge to `main` leaves them to the host, as the published
  index always has.
- A weekly run (Mondays 06:00 UTC), or a manual dispatch, plans every
  host-only app with `--all-host`, changed or not: Plex, Spotify and Steam
  download pinned files from upstream at install time, and one of those files
  can disappear while this repo stands still. Only a fresh build notices, and
  the run fails red if one does, which is the only alert the store needs. Like
  a pull request, it cannot push, sign or publish: `build_push` and `index`
  run only on a merge to `main`.
- The hash covers `vendor/base` too, so a base change rebuilds every app (and
  rebuilds the changed host apps on a pull request).
- The runner offers an update when an app's hash differs from the label on the
  installed image, and refuses a pulled image whose label does not match the
  index's hash.

Jobs: `check` (vendor, lint, tests, shellcheck) -> `plan` (the apps to build)
-> `build` on a pull request, the weekly run or a manual dispatch (each planned
app, including host-only ones, pushed nowhere) or `build_push` on a merge to
`main` (the same build for publishable apps, pushed and signed) -> `index`
(`index.json`, `icons.tar.gz`, the `redistribute: false` build folders; pushed
as one signed OCI artifact).

The `index` job runs on every merge to `main`, whether or not anything was
built: a recipe, an icon or a host app's build folder changes with nothing to
build, and a household only sees such a change through a new index. When the
new artifact is byte-identical to the published one apart from its serial (a
README-only merge), it publishes nothing instead of making every host fetch
the same recipes again.

Two rules keep the store from moving backwards or trusting itself:

- The serial is the run number, and a re-run of an older run keeps its number,
  so `ci/index.py` refuses a serial that is not newer than the published one.
  Re-run the newest run instead.
- Before the previous index decides what to rebuild or reuse, `ci/fetch-index.sh`
  verifies its signature with `ci/store.pub`. An index that does not verify is
  treated as absent: every app is rebuilt and a fresh index is published over
  it. Any fetch failure other than a missing package fails the job, so a token
  or permission problem cannot pass as an empty store.

Publishing is ordered so that `latest` is never unsigned: `ci/publish-index.sh`
pushes the artifact under a `run-<id>-<attempt>` tag, signs the digest `oras`
reported for that push, and only then moves `latest` to it. A failed signature
leaves `latest` on the last signed index (the next run publishes over it).

## The signing key

`COSIGN_PRIVATE_KEY` and `COSIGN_PASSWORD` live in a GitHub environment named
`store-signing`, not in the repo's secrets: only the two jobs that run on a
merge to `main` declare that environment, so no pull request can read them.
The owner creates it once:

1. Settings -> Environments -> New environment `store-signing`.
2. Deployment branches: `main` only.
3. Environment secrets: `COSIGN_PRIVATE_KEY` (the key file's contents) and
   `COSIGN_PASSWORD`.

`ci/store.pub` is the matching public key; Couchdogs ships the same key as
`stack/runner/store.pub`.

Signing uses cosign v3.1.4 with a signing config that names no log: the
transparency log is public and permanent, and the runner checks the key, not
the log.

