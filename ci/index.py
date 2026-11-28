"""The store's index: what the runner lists, installs and updates from.

The index is one JSON file inside one signed OCI artifact. It carries each
app's recipe, icon name, source hash, image digest and size, so the runner
needs no git checkout and no registry call per app. Two things make it cheap
to publish on every merge:

- an app whose source hash equals the previous index's keeps that index's
  image and size, so an untouched app is not rebuilt (the hash covers the base
  folder too, so a base change rebuilds everything);
- the tarballs are written by hand-sorted members with mtime 0 and uid/gid 0,
  so the same tree gives the same bytes and a reviewer can diff a rebuild.

Apps with redistribute: false (Plex, Spotify and Steam) get a build folder in
the artifact instead of an image: the runner builds them on the host, where
their licence allows it (ADR 0030).
"""
import argparse
import gzip
import io
import json
import re
import sys
import tarfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import source  # noqa: E402

VERSION = 1
INDEX_FILE = "index.json"
ICONS_FILE = "icons.tar.gz"
DEFAULT_REGISTRY = "ghcr.io/citizenjc"
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


class IndexProblem(Exception):
    """The index cannot be built; the previous one stays live."""


def app_image(registry: str, app: str) -> str:
    return f"{registry}/couchdogs-app-{app}"


def load_previous(path: Path | None) -> dict | None:
    """The last published index, or None on the first run.

    A previous index that cannot be read is an error: silently rebuilding
    everything would hide a broken fetch and churn every image.
    """
    if path is None or not path.is_file():
        return None
    data = json.loads(path.read_text())
    if data.get("version") != VERSION:
        raise IndexProblem(f"{path}: version {data.get('version')!r}, expected {VERSION}")
    return data


def load_built(folder: Path | None) -> dict[str, dict]:
    """The images this run built: one JSON file per app ({id, digest, size})."""
    built: dict[str, dict] = {}
    if folder is None:
        return built
    for file in sorted(folder.glob("*.json")):
        data = json.loads(file.read_text())
        app = data.get("id")
        digest = data.get("digest", "")
        size = data.get("size")
        if not app or not DIGEST_RE.match(digest):
            raise IndexProblem(f"{file}: expected {{id, digest: sha256:<64 hex>, size}}, got {data!r}")
        if not isinstance(size, int) or size <= 0:
            raise IndexProblem(f"{file}: size must be a positive integer, got {size!r}")
        built[app] = data
    return built


def reused(previous_entry: dict | None, app: str, digest: str, registry: str) -> dict | None:
    """The previous index's entry for an app whose files did not change.

    Reuse is what keeps a merge cheap: an untouched app keeps the digest and
    size it was published with. An entry from another registry is not reused,
    since the store would install from a path it no longer publishes.
    """
    if not previous_entry or previous_entry.get("source") != digest:
        return None
    if not (previous_entry.get("image") or "").startswith(f"{app_image(registry, app)}@"):
        return None
    return previous_entry


def redistributes(recipe: dict) -> bool:
    """Whether the store may publish this app's image.

    Only a literal `true` (or no key at all) publishes: a typo in a recipe
    must fail towards building on the host, never towards publishing an image
    whose licence may not allow it. ci/lint.py refuses the typo anyway.
    """
    return (recipe.get("store") or {}).get("redistribute", True) is True


def recipe_of(root: Path, app: str) -> dict:
    data = yaml.safe_load((root / "apps" / app / "recipe.yaml").read_text())
    if not isinstance(data, dict) or data.get("id") != app:
        raise IndexProblem(f"apps/{app}/recipe.yaml: not a recipe for {app!r} (run ci/lint.py)")
    return data


def build_index(root: Path, serial: int, base_ref: str, registry: str,
                previous: dict | None, built: dict[str, dict]) -> dict:
    """The index.json body, in the order and shape the runner reads."""
    # The serial is the run number, and a re-run of an older run keeps its
    # number: publishing it would move the store backwards, so refuse.
    published = (previous or {}).get("serial")
    if published is not None and serial <= published:
        raise IndexProblem(
            f"serial {serial} is not newer than the published index's {published}: "
            "a re-run of an older run cannot publish, run the newest run again")
    old = {entry["id"]: entry for entry in (previous or {}).get("apps", [])}
    apps = []
    problems = []
    for app in source.app_ids(root):
        recipe = recipe_of(root, app)
        redistribute = redistributes(recipe)
        entry = {
            "id": app,
            "recipe": recipe,
            "icon": recipe.get("icon", ""),
            "redistribute": redistribute,
            "source": source.source_hash(root, app),
            "image": None,
            "size": None,
        }
        if redistribute:
            was = reused(old.get(app), app, entry["source"], registry)
            if was:
                entry["image"] = was["image"]
                entry["size"] = was["size"]
            elif app in built:
                # The digest, never the tag: a tag can move between the build
                # and the pull (Review Focus).
                entry["image"] = f"{app_image(registry, app)}@{built[app]['digest']}"
                entry["size"] = built[app]["size"]
            else:
                problems.append(f"{app}: source changed (or the app is new) and nothing was built for it")
        apps.append(entry)
    if problems:
        raise IndexProblem("; ".join(problems))
    return {"version": VERSION, "serial": serial, "base_ref": base_ref, "apps": apps}


def host_unchanged(previous_entry: dict | None, digest: str) -> bool:
    """Whether a previous index already has this host app at this source.

    A redistribute: false app has no image to compare: its source hash is the
    whole record the index keeps of it. A previous entry that is not a host
    app cannot stand in for one, so a change of kind rebuilds it.
    """
    return bool(previous_entry) and previous_entry.get("redistribute") is False \
        and previous_entry.get("source") == digest


def plan(root: Path, registry: str, previous: dict | None, include_host: bool = False,
         all_host: bool = False) -> dict:
    """The apps this run builds: changed source, and pullable at all.

    A redistribute: false app is left out on a merge to main: its build folder
    travels in the artifact and the host builds it. A pull request passes
    include_host, so every changed host app is built too, with the docker
    driver the host uses, to prove it builds before merge (never pushed: its
    licence keeps the image off the registry). The weekly run, and a manual
    dispatch, pass all_host, which builds every host app even when its source
    has not changed: the pinned download behind one can disappear without this
    repo changing, and only a build from the current pins notices.
    """
    old = {entry["id"]: entry for entry in (previous or {}).get("apps", [])}
    include = []
    for app in source.app_ids(root):
        recipe = recipe_of(root, app)
        digest = source.source_hash(root, app)
        if redistributes(recipe):
            if reused(old.get(app), app, digest, registry) is None:
                include.append({"app": app, "source": digest, "image": app_image(registry, app)})
        elif all_host or (include_host and not host_unchanged(old.get(app), digest)):
            include.append({"app": app, "source": digest, "image": app_image(registry, app)})
    return {"include": include}


def folder_members(folder: Path) -> list[tuple[str, Path]]:
    """(name in the tar, file) for a folder, sorted by name.

    A git checkout holds no empty folders, so files alone keep the tree whole.
    """
    members = []
    for path in folder.rglob("*"):
        rel = path.relative_to(folder)
        if "__pycache__" in rel.parts or not path.is_file():
            continue
        members.append((rel.as_posix(), path))
    return sorted(members, key=lambda member: member[0])


def write_targz(out: Path, members: list[tuple[str, Path]]) -> None:
    """A .tar.gz whose bytes depend only on the file names and the file bytes.

    Sorted members, mtime 0, uid/gid 0, no owner names, mode 0644 (0755 when
    the checkout has it executable), gzip without a timestamp: the same tree
    gives the same bytes, so a rebuild shows as unchanged in the registry.
    """
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as tar:
        # Sorted here, not by the caller: the order is part of the bytes.
        for name, path in sorted(members, key=lambda member: member[0]):
            data = path.read_bytes()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mode = 0o755 if path.stat().st_mode & 0o111 else 0o644
            tar.addfile(info, io.BytesIO(data))
    with out.open("wb") as file, gzip.GzipFile(filename="", mode="wb", fileobj=file, mtime=0) as gz:
        gz.write(raw.getvalue())


def write_out(out: Path, root: Path, index: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    # A stale build folder from an older run would be pushed beside the new
    # index and tell the runner to build an app that is gone.
    for stale in out.glob("build-*.tar.gz"):
        stale.unlink()
    (out / INDEX_FILE).write_text(json.dumps(index, indent=2) + "\n")
    icons = [(f"{entry['id']}/{entry['icon']}", root / "apps" / entry["id"] / entry["icon"])
             for entry in index["apps"]]
    write_targz(out / ICONS_FILE, icons)
    for entry in index["apps"]:
        if not entry["redistribute"]:
            folder = root / "apps" / entry["id"] / "image"
            # Members are "<id>/...", like the icons: the runner extracts the
            # layer into its build cache and gets build/<id>/ to build from.
            write_targz(out / f"build-{entry['id']}.tar.gz",
                        [(f"{entry['id']}/{name}", path) for name, path in folder_members(folder)])


def same_artifact(out: Path, previous: Path | None) -> tuple[bool, str]:
    """Whether the artifact we just wrote equals the published one but for its serial.

    A merge to main that changes no app's files still runs CI, and publishing
    an identical artifact would bump the serial for nothing: every host would
    fetch it again to find the same recipes. The serial is the run number, so
    it is the one field allowed to move; the tarballs are reproducible, which
    makes the rest a byte compare.
    """
    if previous is None or not (previous / INDEX_FILE).is_file():
        return False, "no previous index to compare with"
    try:
        written = json.loads((out / INDEX_FILE).read_text())
        published = json.loads((previous / INDEX_FILE).read_text())
    except (OSError, ValueError) as e:
        return False, f"cannot read an index ({e})"
    if {**written, "serial": 0} != {**published, "serial": 0}:
        return False, "index.json differs"
    ours = sorted(path.name for path in out.iterdir() if path.is_file())
    # A build folder that was added or dropped changes what the host builds,
    # even when index.json's entry list looks the same to a careless reader.
    if ([name for name in ours if name.startswith("build-")] !=
            sorted(path.name for path in previous.glob("build-*.tar.gz"))):
        return False, "a build folder was added or removed"
    for name in ours:
        if name == INDEX_FILE:
            continue  # compared as data above, where the serial is masked
        published_file = previous / name
        if not published_file.is_file() or published_file.read_bytes() != (out / name).read_bytes():
            return False, f"{name} differs"
    return True, "same as the published one, only the serial moves"


def base_ref_of(root: Path) -> str:
    return (root / "BASE_REF").read_text().strip()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    plan_parser = commands.add_parser("plan", help="write the build matrix for the apps whose source changed")
    plan_parser.add_argument("--root", type=Path, default=ROOT)
    plan_parser.add_argument("--previous", type=Path, default=None)
    plan_parser.add_argument("--registry", default=DEFAULT_REGISTRY)
    plan_parser.add_argument("--out", type=Path, required=True)
    plan_parser.add_argument(
        "--include-host", action="store_true",
        help="also build changed redistribute: false apps (pull requests)")
    plan_parser.add_argument(
        "--all-host", action="store_true",
        help="also build every redistribute: false app, changed or not (weekly and manual runs)")

    index_parser = commands.add_parser("index", help="write index.json and the artifact's tarballs")
    index_parser.add_argument("--root", type=Path, default=ROOT)
    index_parser.add_argument("--previous", type=Path, default=None)
    index_parser.add_argument("--built", type=Path, default=None)
    index_parser.add_argument("--registry", default=DEFAULT_REGISTRY)
    index_parser.add_argument("--serial", type=int, required=True)
    index_parser.add_argument("--base-ref", default=None)
    index_parser.add_argument("--out", type=Path, required=True)

    compare_parser = commands.add_parser("compare", help="exit 0 when the artifact only differs in its serial")
    compare_parser.add_argument("--out", type=Path, required=True)
    compare_parser.add_argument("--previous", type=Path, default=None)

    args = parser.parse_args(argv[1:])
    if args.command == "compare":
        same, reason = same_artifact(args.out, args.previous)
        print(f"compare: {reason}")
        return 0 if same else 1
    root = args.root.resolve()
    try:
        previous = load_previous(args.previous)
        if args.command == "plan":
            matrix = plan(root, args.registry, previous, include_host=args.include_host,
                          all_host=args.all_host)
            args.out.write_text(json.dumps(matrix, indent=2) + "\n")
            print(f"plan: {len(matrix['include'])} app(s) to build"
                  + (": " + ", ".join(entry["app"] for entry in matrix["include"]) if matrix["include"] else ""))
            return 0
        index = build_index(root, args.serial, args.base_ref or base_ref_of(root),
                            args.registry, previous, load_built(args.built))
        write_out(args.out, root, index)
    except IndexProblem as e:
        print(f"index: {e}")
        return 1
    pulled = sum(1 for entry in index["apps"] if entry["image"])
    print(f"index: {len(index['apps'])} apps, {pulled} with an image, "
          f"{len(index['apps']) - pulled} built on the host, serial {index['serial']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
