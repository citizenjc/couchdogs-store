# Couchdogs store

The apps Couchdogs installs, and the CI that builds, signs and publishes them.

[Couchdogs](https://github.com/citizenjc/couchdogs) is the living-room console
that runs on the TV's host: it keeps the base image, the recipe parser and the
runner. This repo keeps each app: its recipe, the folder its image is built
from, its icon and, where it earns it, its tests.

On a merge to `main`, CI builds the apps whose files changed, pushes each image
to `ghcr.io/citizenjc/couchdogs-app-<id>`, signs it, and publishes one signed
index at `ghcr.io/citizenjc/couchdogs-store-index` (tag `latest`). The runner
fetches that index, verifies the signature, and installs an app by pulling the
image digest the index names. Nothing is built on the host except the apps
marked `redistribute: false`.

The repo is private for now. The design, the reasons and the exact index format
are in Couchdogs' ADR 0030 (`docs/decisions/0030-store-from-a-signed-companion-repo.md`).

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

## Add or change an app

1. `apps/<id>/recipe.yaml`, with `id` equal to the folder name, `image:
   couchdogs-<id>:local` and a `store:` block whose `build` is the same id.
2. `apps/<id>/image/Dockerfile`, starting `FROM couchdogs-base:local`, and
   whatever it copies. Pin every version and check every download by hash.
3. `apps/<id>/<icon>` and `icon: <file>` in the recipe (a file name, no path).
4. Any `security:` entry needs a `why:` line, in plain words: it loosens
   Docker's sandbox and the household sees that line on the app's card.
5. Run the checks before opening a PR:

```bash
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r ci/requirements-test.txt
.venv/bin/python ci/check_vendor.py
.venv/bin/python ci/lint.py
.venv/bin/python -m pytest -q ci/tests apps
```

`ci/requirements.txt` and `ci/requirements-test.txt` pin every package with the
hashes PyPI publishes, so what runs in CI is the artifact that was reviewed.

6. Open a PR. CI checks, lints, tests and builds every changed app without
   pushing anything. A merge to `main` publishes.

The recipe format is Couchdogs' own (`vendor/recipes.py` is the parser the
runner uses, so a recipe CI accepts is one the runner accepts). Mounts name a
household folder (`roms`, `bios`, `media`, `games`), never a host path.

## Why some apps are built on the host

`store.redistribute: false` means the app's licence may not allow publishing
its image. Plex HTPC and Steam are marked so: their images never leave a
household's own machine, CI never builds them, and the index carries the build
folder (`build-<id>.tar.gz`) instead of an image digest. The runner builds such
an app on the host from that folder, on the host's own base image, and compares
its `couchdogs.source` label the same way it compares a pulled image's.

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
- The hash covers `vendor/base` too, so a base change rebuilds every app.
- The runner offers an update when an app's hash differs from the label on the
  installed image, and refuses a pulled image whose label does not match the
  index's hash.

Jobs: `check` (vendor, lint, tests, shellcheck) -> `plan` (the apps to build)
-> `build` on a pull request (each changed app, pushed nowhere) or `build_push`
on a merge to `main` (the same build, pushed and signed) -> `index`
(`index.json`, `icons.tar.gz`, the `redistribute: false` build folders; pushed
as one signed OCI artifact).

The `index` job runs on every merge to `main`, whether or not anything was
built: a recipe, an icon or a Plex/Steam build folder changes with nothing to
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

### The signing key

`COSIGN_PRIVATE_KEY` and `COSIGN_PASSWORD` live in a GitHub environment named
`store-signing`, not in the repo's secrets: only the two jobs that run on a
merge to `main` declare that environment, so no pull request can read them.
The owner creates it once:

1. Settings -> Environments -> New environment `store-signing`.
2. Deployment branches: `main` only.
3. Environment secrets: `COSIGN_PRIVATE_KEY` (the key file's contents) and
   `COSIGN_PASSWORD`.

`ci/store.pub` is a placeholder until the owner sends `cosign.pub`: the same
key is shipped in Couchdogs as `stack/runner/store.pub`. Until it is replaced,
every verification fails, which means every run rebuilds every app and
publishes a fresh index. That is the safe direction, and it stops once the real
public key is committed.

Signing uses cosign v3.1.4 with a signing config that names no log: the
transparency log is public, and a key-based signature would write this private
repo's name into it.

## Credits

These apps came from Couchdogs, which built them on the work of others.

| Part | From | Licence |
|---|---|---|
| App icons (`apps/*/<icon>`) | Each app's own icon: ES-DE's from its AppImage ([ES-DE](https://es-de.org)), Plex's from the Plex HTPC Flatpak (Plex trademark, shown only to open Plex), VacuumTube's from its app ([VacuumTube](https://github.com/shy1132/VacuumTube)), Jellyfin's from Jellyfin Desktop ([jellyfin-desktop](https://github.com/jellyfin/jellyfin-desktop)), Steam's from Valve's launcher (Valve trademark, shown only to open Steam) | as the app |
| How the ES-DE, Plex HTPC, Jellyfin and Steam images install their apps (`apps/*/image/`) | Wildlife app images ([gow](https://github.com/games-on-whales/gow) `c6f3f3d`), Games on Whales | MIT |
| `vendor/base/` (entrypoint, device groups, udev hook) | Wildlife base image ([gow](https://github.com/games-on-whales/gow) `c6f3f3d`), Games on Whales | MIT |

The apps themselves keep their own licences: ES-DE (MIT), Dolphin (GPL-2.0+),
PCSX2 (GPL-3.0+), Cemu (MPL-2.0), RetroArch (GPL-3.0), Gamescope
(BSD-2-Clause), Plex HTPC (proprietary, from Flathub), VacuumTube (MIT),
Jellyfin Desktop (GPL-2.0), Steam (proprietary, Valve; downloaded by its own
launcher).

## Licence

See [LICENSE](LICENSE).
