<p align="center"><img src=".github/couchdogs-logo.svg" alt="Couchdogs" width="440"></p>

<h3 align="center">The Couchdogs app store.<br>Built and signed in the open, and anyone can add an app.</h3>

<br>

[Couchdogs](https://github.com/citizenjc/couchdogs) is a living-room console for your home server. Its Store screen lists the apps in this repo: open one, press Install, and it appears on the home screen of the TV and every other screen in the house. This repo holds each app's recipe, image and icon, and the CI that builds, signs and publishes them.

## The apps

| | App | What it is | For |
|---|---|---|---|
| <img src="apps/es-de/es-de.svg" width="40" alt=""> | **EmulationStation** | Retro games from your ROM folder, with the emulators (RetroArch, Dolphin, PCSX2, Cemu) | Play |
| <img src="apps/steam/steam.png" width="40" alt=""> | **Steam** | Steam in Big Picture mode; games install into your library's games folder | Play |
| <img src="apps/plex/plex.png" width="40" alt=""> | **Plex** | Plex HTPC: your Plex server's films, shows and music | Watch |
| <img src="apps/jellyfin/jellyfin.svg" width="40" alt=""> | **Jellyfin** | Jellyfin Desktop: your Jellyfin server's films, shows and music | Watch |
| <img src="apps/vacuumtube/youtube.svg" width="40" alt=""> | **YouTube** | YouTube's TV app ([VacuumTube](https://github.com/shy1132/VacuumTube)), with controller support | Watch |
| <img src="apps/youtube-music/youtube-music.svg" width="40" alt=""> | **YouTube Music** | YouTube Music's desktop site, in [VacuumTube](https://github.com/shy1132/VacuumTube), with a focus layer for the pad and a TV remote | Watch |
| <img src="apps/rtp-play/rtp-play.svg" width="40" alt=""> | **RTP Play** | RTP's live TV and radio, the guide with catch-up, and programmes on demand, in our own controller-first app | Watch |
| <img src="apps/dopeiptv/dopeiptv.png" width="40" alt=""> | **dopeIPTV** | An IPTV player (upstream [dopeIPTV](https://github.com/slimture/dopeIPTV) 1.7.1 with [our fork](https://github.com/citizenjc/dopeIPTV)'s TV-mode Add source) for your household's own legal M3U or Xtream source, in TV mode | Watch |
| <img src="apps/spotify/spotify.svg" width="40" alt=""> | **Spotify** | Spotify's desktop client ([Flathub](https://flathub.org/apps/com.spotify.Client)); the TV also becomes a Spotify Connect speaker for your phone | Watch |

This is where the store starts, not where it ends. Missing an app your household uses? [Ask for it](https://github.com/citizenjc/couchdogs-store/issues/new?template=app-request.yml) (no code needed), or [add it yourself](#add-or-change-an-app).

Every app runs in its own container with a memory limit, sees only the household folders it asks for (ROMs, media, games), and its store card says in plain words anything it needs beyond that. Images are signed, and Couchdogs refuses one that does not match the signed index. Plex's, Spotify's and Steam's licences may not allow publishing their images, so your server builds them itself when you install them, which takes longer the first time.

## Add or change an app

Read [CONTRIBUTING.md](CONTRIBUTING.md) first (one app per pull request, credit,
sign-off). Then:

1. `apps/<id>/recipe.yaml`, with `id` equal to the folder name, `image:
   couchdogs-<id>:local` and a `store:` block whose `build` is the same id.
2. `apps/<id>/image/Dockerfile`, starting `FROM couchdogs-base:local`, and
   whatever it copies. Pin every version and check every download by hash.
   Prefer the app's own release: its AppImage or its official package. Use a
   Flatpak only when it carries the app itself (no `extra-data`). An
   `extra-data` Flatpak downloads the app at install time and runs its
   `apply_extra` in a sandbox a Docker build cannot create; download the same
   file its manifest pins, check its sha256, and unpack it the way
   `apply_extra` does (see `apps/spotify/image/`).
3. `apps/<id>/image/third-party.yaml` for every non-package component (an
   AppImage, a tarball, anything under `/opt`): one entry with its name,
   version, licence, source URL, the licence text's path in the image, and its
   `/opt` folder. Copy the file into the image and run `couchdogs-notice` as
   the last build step (ADR 0045).
4. `apps/<id>/<icon>` and `icon: <file>` in the recipe (a file name, no path).
5. Any `security:` entry needs a `why:` line, in plain words: it loosens
   Docker's sandbox and the household sees that line on the app's card.
6. Record the app's source hash: `python3 ci/source.py` prints every
   app's hash; add your app's line to `ci/tests/app_sources.json`. The tests
   hold every published image to its recorded hash, so an image never changes
   by accident. Record it again whenever you change `apps/<id>/image/`.
7. If the app's licence does not allow publishing its image
   (`redistribute: false`, built on the household's server like Plex), add its
   id to `HOST_APPS` in `ci/tests/test_index.py`, so that choice is deliberate.
8. Run the checks before opening a PR:

```bash
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r ci/requirements-test.txt
.venv/bin/python ci/check_vendor.py
.venv/bin/python ci/lint.py
.venv/bin/python -m pytest -q ci/tests apps
```

`ci/requirements.txt` and `ci/requirements-test.txt` pin every package with the
hashes PyPI publishes, so what runs in CI is the artifact that was reviewed.

9. Open a PR. CI checks, lints, tests and builds every changed app, host-only
   apps included (they build, then are discarded, never pushed). A merge to
   `main` publishes.

The recipe format is Couchdogs' own (the parser in `vendor/recipes.py` is the one the
runner uses, so a recipe CI accepts is one the runner accepts). Mounts name a
household folder (`roms`, `bios`, `media`, `games`), never a host path.

## How it works

CI builds each changed app on a pull request, including the host-only ones,
and discards the images; a merge publishes the ones whose licences allow it,
signs them, and publishes one signed index that every Couchdogs install reads. [docs/how-it-works.md](docs/how-it-works.md) covers the files, the published index, how CI decides what to rebuild, and the signing key.

## Support the project

If Couchdogs replaced the box under your TV, you can support it on [GitHub Sponsors](https://github.com/sponsors/citizenjc).

## Credits

These apps came from Couchdogs, which built them on the work of others.

| Part | From | Licence |
|---|---|---|
| App icons (`apps/*/<icon>`) | Each app's own icon: ES-DE's from its AppImage ([ES-DE](https://es-de.org)), Plex's from the Plex HTPC Flatpak (Plex trademark, shown only to open Plex), YouTube's, YouTube Music's and RTP Play's drawn for Couchdogs (a TV with a play mark, a music note or a live dot, not their logos), dopeIPTV's from its repo ([dopeIPTV](https://github.com/slimture/dopeIPTV) `packaging/icons`, v1.7.1, GPL-3.0-or-later), Jellyfin's from Jellyfin Desktop ([jellyfin-desktop](https://github.com/jellyfin/jellyfin-desktop)), Steam's from Valve's launcher (Valve trademark, shown only to open Steam), Spotify's from its Flathub package ([com.spotify.Client](https://github.com/flathub/com.spotify.Client) `a3afae1`, Spotify trademark, shown only to open Spotify) | as the app |
| RTP Play (`apps/rtp-play/`) | Our own app ([couchdogs-rtp-play](https://github.com/citizenjc/couchdogs-rtp-play)), built on RTP's public pages and feeds; unofficial, not made or endorsed by RTP. Runs on castLabs' [Electron for Content Security](https://github.com/castlabs/electron-releases) so protected episodes play; Google's Widevine CDM is downloaded by it at first launch, never shipped in the image (ADR 0050) | MIT (ECS: castLabs' terms) |
| dopeIPTV (`apps/dopeiptv/`) | Upstream [dopeIPTV](https://github.com/slimture/dopeIPTV) 1.7.1 plus the [Couchdogs fork](https://github.com/citizenjc/dopeIPTV/releases/tag/couchdogs-1.7.1.1)'s TV-mode Add source; the image runs the fork's source with libmpv and FFmpeg from upstream's v1.7.1 AppImage. It ships no playlist, channel, logo or provider; the household supplies its own legal source | GPL-3.0-or-later |
| How the ES-DE, Plex HTPC, Jellyfin and Steam images install their apps (`apps/*/image/`) | Wildlife app images ([gow](https://github.com/games-on-whales/gow) `c6f3f3d`), Games on Whales | MIT |
| `vendor/base/` (entrypoint, device groups, udev hook) | Wildlife base image ([gow](https://github.com/games-on-whales/gow) `c6f3f3d`), Games on Whales | MIT |

The apps themselves keep their own licences: ES-DE (MIT), Dolphin (GPL-2.0+),
PCSX2 (GPL-3.0+), Cemu (MPL-2.0), RetroArch (GPL-3.0), Gamescope
(BSD-2-Clause), Plex HTPC (proprietary, from Flathub), VacuumTube (MIT),
Jellyfin Desktop (GPL-2.0), Spotify (proprietary, from its Flathub package),
Steam (proprietary, Valve; downloaded by its own launcher), RTP Play (our
own, MIT; on castLabs ECS, whose Widevine CDM is proprietary, Google, and
downloaded at first launch), dopeIPTV (GPL-3.0-or-later; its image runs the
Couchdogs fork's source with libmpv and FFmpeg from upstream's AppImage,
which keep their own licences).

## Licence

See [LICENSE](LICENSE).
