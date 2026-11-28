# Contributing to the Couchdogs store

New apps and fixes to existing ones are welcome. There are two ways to get an app into the store:

- **Ask for it.** [Open an app request](https://github.com/citizenjc/couchdogs-store/issues/new?template=app-request.yml): which app, what your household would use it for, and where it comes from. No code needed; someone who can build it picks it up.
- **Add it yourself.** Every app here is a recipe, an image folder and an icon; [README.md](README.md#add-or-change-an-app) says how to add or change one and which checks to run. Open a pull request; if it answers a request, say `Closes #<number>`. No issue is needed first.

- **One app per pull request**, with what you checked: that it installs, starts on a TV or a device, and quits back to the home screen.
- **Credit where it came from.** A recipe adapted from a Games on Whales Wildlife image, or any other project, says so in the Dockerfile's header and keeps that project's licence.
- **Declare what is not a package.** An AppImage, a tarball, or anything else under `/opt` is not covered by the package list, so it needs a line in `apps/<id>/image/third-party.yaml` with its name, version, licence, source URL and the licence text's path in the image; run `couchdogs-notice` last in the Dockerfile (ADR 0045).
- **Plain words on the card.** The household reads the store card and every `security:` entry's `why:` line; write them for someone who does not know Docker.
- **Sign off your commits** (`git commit -s`): it states you may contribute the work under the repo's MIT licence ([Developer Certificate of Origin](https://developercertificate.org/)). There is no CLA; you keep your copyright.

Changes to the base image, the recipe parser or `vendor/` belong in [Couchdogs](https://github.com/citizenjc/couchdogs) itself; its [CONTRIBUTING.md](https://github.com/citizenjc/couchdogs/blob/main/CONTRIBUTING.md) covers that repo.
