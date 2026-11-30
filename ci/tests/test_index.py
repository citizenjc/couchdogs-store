"""The index is what the runner trusts: its bytes, its shape and its reuse.

The tarballs are reproducible byte for byte, an app whose source did not change
keeps its published digest (so a merge does not rebuild the world), and a pull
app has no way into the index without a built digest.
"""
import gzip
import json
import shutil
import tarfile
from pathlib import Path

import pytest

import index as index_mod
import source
from conftest import REPO

DIGEST = "sha256:" + "a" * 64
REGISTRY = "ghcr.io/citizenjc"
PULL_APPS = ("dopeiptv", "es-de", "jellyfin", "rtp-play", "vacuumtube", "youtube-music")
HOST_APPS = ("plex", "spotify", "steam")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    tree = tmp_path / "repo"
    shutil.copytree(REPO / "apps", tree / "apps")
    shutil.copytree(REPO / "vendor" / "base", tree / "vendor" / "base")
    shutil.copy(REPO / "BASE_REF", tree / "BASE_REF")
    return tree


def built(root: Path, apps=PULL_APPS) -> dict[str, dict]:
    # Sizes differ per app so a reused size is visible in the index.
    return {app: {"id": app, "digest": DIGEST, "size": 1000 + i}
            for i, app in enumerate(sorted(apps))}


def publish(root: Path, previous=None, built_apps=None) -> dict:
    return index_mod.build_index(
        root, serial=7, base_ref="base-ref", registry=REGISTRY, previous=previous,
        built=built(root, built_apps or PULL_APPS),
    )


def targz_members(path: Path) -> list[tarfile.TarInfo]:
    with tarfile.open(path, "r:gz") as tar:
        return tar.getmembers()


def test_the_same_tree_gives_the_same_bytes(root, tmp_path):
    members = index_mod.folder_members(root / "apps/plex/image")
    first, second = tmp_path / "a.tar.gz", tmp_path / "b.tar.gz"
    index_mod.write_targz(first, members)
    index_mod.write_targz(second, members)
    assert first.read_bytes() == second.read_bytes()


def test_tar_members_are_normalised(root, tmp_path):
    out = tmp_path / "icons.tar.gz"
    files = sorted((REPO / "apps").glob("*/*.svg")) + sorted((REPO / "apps").glob("*/*.png"))
    index_mod.write_targz(out, [(f"x/{p.name}", p) for p in files])
    members = targz_members(out)
    # Sorted by the name in the tar, which is what makes the bytes stable.
    assert [m.name for m in members] == sorted(f"x/{p.name}" for p in files)
    for member in members:
        assert member.mtime == 0
        assert (member.uid, member.gid) == (0, 0)
        assert (member.uname, member.gname) == ("", "")
        assert member.mode in (0o644, 0o755)


def test_a_file_checked_out_executable_stays_executable(tmp_path):
    # git records only the exec bit; a script that needs it must keep it, and
    # anything else is 0644 so the tar does not depend on the runner's umask.
    folder = tmp_path / "image"
    folder.mkdir()
    (folder / "start.sh").write_text("#!/bin/bash\n")
    (folder / "start.sh").chmod(0o755)
    (folder / "Dockerfile").write_text("FROM scratch\n")
    (folder / "Dockerfile").chmod(0o600)
    out = tmp_path / "x.tar.gz"
    index_mod.write_targz(out, index_mod.folder_members(folder))
    modes = {member.name: member.mode for member in targz_members(out)}
    assert modes == {"start.sh": 0o755, "Dockerfile": 0o644}


def test_gzip_carries_no_timestamp_or_file_name(root, tmp_path):
    out = tmp_path / "icons.tar.gz"
    index_mod.write_targz(out, [("es-de/es-de.svg", root / "apps/es-de/es-de.svg")])
    raw = out.read_bytes()
    assert raw[:2] == b"\x1f\x8b"
    assert raw[3] & 0x08 == 0, "FNAME flag: the file name would leak into the bytes"
    assert raw[4:8] == b"\0\0\0\0", "MTIME must be zero"
    # And it is a real gzip stream, not just a header.
    assert gzip.decompress(raw)


def test_index_has_the_documented_shape(root):
    data = publish(root)
    assert list(data) == ["version", "serial", "base_ref", "apps"]
    assert (data["version"], data["serial"], data["base_ref"]) == (1, 7, "base-ref")
    assert [entry["id"] for entry in data["apps"]] == list(source.app_ids(root))
    for entry in data["apps"]:
        assert list(entry) == ["id", "recipe", "icon", "redistribute", "source", "image", "size"]
        assert entry["recipe"]["id"] == entry["id"]
        assert entry["icon"] == entry["recipe"]["icon"]
        assert entry["source"] == source.source_hash(root, entry["id"])
        if entry["redistribute"]:
            assert entry["image"] == f"{REGISTRY}/couchdogs-app-{entry['id']}@{DIGEST}"
            assert isinstance(entry["size"], int) and entry["size"] > 0
        else:
            assert entry["image"] is None and entry["size"] is None


def test_only_licensed_apps_are_built_on_the_host(root):
    data = publish(root)
    host = [entry["id"] for entry in data["apps"] if not entry["redistribute"]]
    assert host == list(HOST_APPS)


def test_unchanged_source_keeps_the_published_image_and_size(root):
    first = publish(root)
    # A merge that touches nothing this app uses: no digest, no size, no churn.
    second = index_mod.build_index(root, serial=8, base_ref="base-ref", registry=REGISTRY,
                                   previous=first, built={})
    assert [entry["image"] for entry in second["apps"]] == [entry["image"] for entry in first["apps"]]


def test_a_serial_that_is_not_newer_is_refused(root):
    # github.run_number does not grow when an older run is re-run: publishing
    # it would move the store backwards.
    first = publish(root)  # serial 7
    for serial in (7, 6, 1):
        with pytest.raises(index_mod.IndexProblem) as error:
            index_mod.build_index(root, serial=serial, base_ref="base-ref", registry=REGISTRY,
                                  previous=first, built={})
        assert "not newer" in str(error.value)
    assert index_mod.build_index(root, serial=8, base_ref="base-ref", registry=REGISTRY,
                                 previous=first, built={})["serial"] == 8


def test_main_refuses_a_re_run_of_an_older_run(root, tmp_path, capsys):
    first = tmp_path / "first"
    index_mod.write_out(first, root, publish(root))
    code = index_mod.main(["index.py", "index", "--root", str(root), "--previous", str(first / "index.json"),
                           "--serial", "7", "--out", str(tmp_path / "out")])
    assert code == 1 and "not newer" in capsys.readouterr().out


def test_a_changed_source_needs_a_build(root):
    first = publish(root)
    (root / "apps/jellyfin/image/start.sh").write_text("#!/bin/bash\nexit 0\n")
    with pytest.raises(index_mod.IndexProblem) as error:
        index_mod.build_index(root, serial=8, base_ref="base-ref", registry=REGISTRY,
                              previous=first, built={})
    assert "jellyfin" in str(error.value)


def test_an_image_under_another_registry_is_not_reused(root):
    first = publish(root)
    for entry in first["apps"]:
        if entry["image"]:
            entry["image"] = entry["image"].replace(REGISTRY, "ghcr.io/someone", 1)
    matrix = index_mod.plan(root, REGISTRY, first)
    assert [entry["app"] for entry in matrix["include"]] == sorted(PULL_APPS)


def test_a_typo_in_redistribute_fails_towards_the_host(root):
    # The parser refuses a non-boolean; the index must not publish anyway.
    path = root / "apps/jellyfin/recipe.yaml"
    path.write_text(path.read_text().replace("  build: jellyfin", "  build: jellyfin\n  redistribute: \"false\""))
    data = index_mod.build_index(root, serial=7, base_ref="base-ref", registry=REGISTRY,
                                 previous=None, built=built(root, ("dopeiptv", "es-de", "rtp-play", "vacuumtube", "youtube-music")))
    jellyfin = next(entry for entry in data["apps"] if entry["id"] == "jellyfin")
    assert (jellyfin["image"], jellyfin["size"], jellyfin["redistribute"]) == (None, None, False)
    assert "jellyfin" not in [entry["app"] for entry in index_mod.plan(root, REGISTRY, None)["include"]]


def test_a_changed_base_rebuilds_every_pull_app(root):
    first = publish(root)
    (root / "vendor/base/Dockerfile").write_text("FROM scratch\n")
    matrix = index_mod.plan(root, REGISTRY, first)
    assert [entry["app"] for entry in matrix["include"]] == sorted(PULL_APPS)


def test_plan_is_empty_when_nothing_changed(root):
    assert index_mod.plan(root, REGISTRY, publish(root)) == {"include": []}


def test_plan_lists_a_new_app_and_never_a_host_built_one(root):
    matrix = index_mod.plan(root, REGISTRY, None)
    assert [entry["app"] for entry in matrix["include"]] == sorted(PULL_APPS)
    assert matrix["include"][0]["image"] == f"{REGISTRY}/couchdogs-app-{min(PULL_APPS)}"


def test_plan_includes_a_changed_host_app_only_when_asked(root):
    # A pull request builds a changed Plex/Spotify/Steam image to prove it
    # builds, with the docker driver the host uses; a merge to main leaves
    # those apps to the host, as before.
    first = publish(root)
    (root / "apps/spotify/image/start.sh").write_text("#!/bin/bash\nexit 0\n")
    assert "spotify" not in [entry["app"] for entry in index_mod.plan(root, REGISTRY, first)["include"]]
    matrix = index_mod.plan(root, REGISTRY, first, include_host=True)
    assert [entry["app"] for entry in matrix["include"]] == ["spotify"]
    assert matrix["include"][0]["image"] == f"{REGISTRY}/couchdogs-app-spotify"


def test_plan_skips_an_unchanged_host_app_when_including_host(root):
    # The previous index already records the host app's source, so a pull
    # request that does not touch it builds nothing.
    assert index_mod.plan(root, REGISTRY, publish(root), include_host=True) == {"include": []}


def test_plan_includes_every_new_host_app_when_including_host(root):
    matrix = index_mod.plan(root, REGISTRY, None, include_host=True)
    assert [entry["app"] for entry in matrix["include"]] == sorted(PULL_APPS + HOST_APPS)


def test_plan_all_host_rebuilds_every_host_app_even_when_unchanged(root):
    # The weekly run exists because a pinned upstream download can disappear
    # without this repo changing: the previous index saying "unchanged" must
    # not keep the build from running.
    previous = publish(root)
    assert index_mod.plan(root, REGISTRY, previous, include_host=True) == {"include": []}
    matrix = index_mod.plan(root, REGISTRY, previous, all_host=True)
    assert [entry["app"] for entry in matrix["include"]] == sorted(HOST_APPS)
    assert all(entry["image"].startswith(f"{REGISTRY}/couchdogs-app-")
               for entry in matrix["include"])


def test_plan_rebuilds_a_host_app_whose_previous_entry_was_pullable(root):
    # The same id used to be published; a change to redistribute: false must
    # not read as "unchanged" because the old entry was a different kind.
    previous = publish(root)
    for entry in previous["apps"]:
        if entry["id"] == "spotify":
            entry["redistribute"] = True
            entry["image"] = f"{REGISTRY}/couchdogs-app-spotify@{DIGEST}"
            entry["size"] = 1
    matrix = index_mod.plan(root, REGISTRY, previous, include_host=True)
    assert [entry["app"] for entry in matrix["include"]] == ["spotify"]


def test_a_previous_index_of_another_version_is_refused(root, tmp_path):
    path = tmp_path / "previous.json"
    path.write_text(json.dumps({"version": 2, "apps": []}))
    with pytest.raises(index_mod.IndexProblem):
        index_mod.load_previous(path)


def test_a_built_digest_must_be_a_digest(root, tmp_path):
    folder = tmp_path / "built"
    folder.mkdir()
    (folder / "plex.json").write_text(json.dumps({"id": "plex", "digest": "sha256:latest", "size": 1}))
    with pytest.raises(index_mod.IndexProblem):
        index_mod.load_built(folder)


def test_a_missing_built_folder_means_nothing_was_built(tmp_path):
    # The index job runs with no artifacts when no app needed a build.
    assert index_mod.load_built(tmp_path / "nothing") == {}


def test_out_holds_index_icons_and_only_host_build_folders(root, tmp_path):
    out = tmp_path / "dist"
    index_mod.write_out(out, root, publish(root))
    assert sorted(p.name for p in out.iterdir()) == sorted(
        ["index.json", "icons.tar.gz"] + [f"build-{app}.tar.gz" for app in HOST_APPS])
    icons = [member.name for member in targz_members(out / "icons.tar.gz")]
    assert icons == sorted(f"{entry['id']}/{entry['icon']}" for entry in publish(root)["apps"])
    build = [member.name for member in targz_members(out / "build-plex.tar.gz")]
    # "<id>/..." like the icons, so the runner extracts the layer into its
    # build cache and builds from build/<id>/.
    assert build == sorted(f"plex/{p.relative_to(root / 'apps/plex/image').as_posix()}"
                           for p in (root / "apps/plex/image").rglob("*") if p.is_file())


def test_out_drops_a_build_folder_for_an_app_that_is_gone(root, tmp_path):
    out = tmp_path / "dist"
    out.mkdir()
    (out / "build-plex.tar.gz").write_bytes(b"old")
    index_mod.write_out(out, root, publish(root))
    assert (out / "build-plex.tar.gz").read_bytes() != b"old"


def published_index(folder: Path) -> dict:
    return json.loads((folder / "index.json").read_text())


def test_a_recipe_only_change_keeps_the_images_and_publishes_a_new_index(root, tmp_path):
    # A merge that only touches a recipe (a why line, a memory limit) must
    # still reach households: nothing is rebuilt, and the index changes.
    first = tmp_path / "first"
    index_mod.write_out(first, root, publish(root))
    recipe = root / "apps/jellyfin/recipe.yaml"
    recipe.write_text(recipe.read_text().replace("mem_limit: 2g", "mem_limit: 3g"))
    out = tmp_path / "second"
    index_mod.write_out(out, root, publish(root))
    assert ([entry["image"] for entry in published_index(out)["apps"]]
            == [entry["image"] for entry in published_index(first)["apps"]])
    assert index_mod.same_artifact(out, first) == (False, "index.json differs")


def test_an_unchanged_tree_compares_equal_apart_from_the_serial(root, tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    index_mod.write_out(first, root, publish(root))
    index_mod.write_out(second, root, {**publish(root), "serial": 99})
    assert index_mod.same_artifact(second, first) == (True, "same as the published one, only the serial moves")


def test_a_changed_build_folder_is_a_change(root, tmp_path):
    # A merge to main does not build Plex, Spotify or Steam, so their build
    # folder is the only thing that carries a fix to households: it must not
    # compare equal, or nobody would fetch the fix.
    first, second = tmp_path / "first", tmp_path / "second"
    index_mod.write_out(first, root, publish(root))
    (root / "apps/plex/image/start.sh").write_text("#!/bin/bash\nexit 0\n")
    index_mod.write_out(second, root, publish(root))
    assert index_mod.same_artifact(second, first)[0] is False


def test_a_removed_app_is_a_change(root, tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    index_mod.write_out(first, root, publish(root))
    shutil.rmtree(root / "apps/vacuumtube")
    index_mod.write_out(second, root, published_like(root, ("dopeiptv", "es-de", "jellyfin", "rtp-play", "youtube-music")))
    same, reason = index_mod.same_artifact(second, first)
    assert not same and reason in ("index.json differs", "a build folder was added or removed")


def published_like(root: Path, apps) -> dict:
    return index_mod.build_index(root, serial=7, base_ref="base-ref", registry=REGISTRY,
                                 previous=None, built=built(root, apps))


def test_compare_without_a_previous_artifact_is_a_change(root, tmp_path):
    out = tmp_path / "dist"
    index_mod.write_out(out, root, publish(root))
    assert index_mod.same_artifact(out, None) == (False, "no previous index to compare with")
    assert index_mod.same_artifact(out, tmp_path / "missing") == (False, "no previous index to compare with")


def test_compare_exits_zero_only_when_nothing_changed(root, tmp_path, capsys):
    first, second = tmp_path / "first", tmp_path / "second"
    index_mod.write_out(first, root, publish(root))
    index_mod.write_out(second, root, {**publish(root), "serial": 99})
    assert index_mod.main(["index.py", "compare", "--out", str(second), "--previous", str(first)]) == 0
    # An icon is not part of the source hash, so nothing is rebuilt and
    # index.json does not change: the icons tarball has to carry the fix.
    (root / "apps/es-de/es-de.svg").write_text("<svg>new icon</svg>\n")
    index_mod.write_out(second, root, {**publish(root), "serial": 99})
    assert index_mod.main(["index.py", "compare", "--out", str(second), "--previous", str(first)]) == 1
    assert "icons.tar.gz differs" in capsys.readouterr().out


def test_index_json_is_readable_json_with_a_final_newline(root, tmp_path):
    out = tmp_path / "dist"
    index_mod.write_out(out, root, publish(root))
    text = (out / "index.json").read_text()
    assert text.endswith("\n") and json.loads(text)["version"] == 1


def test_main_writes_the_artifact_and_fails_loudly(root, tmp_path, capsys):
    out, built_dir = tmp_path / "dist", tmp_path / "built"
    built_dir.mkdir()
    for app in PULL_APPS:
        (built_dir / f"{app}.json").write_text(json.dumps({"id": app, "digest": DIGEST, "size": 10}))
    def run(serial: str, built: Path | None, out: Path) -> int:
        argv = ["index.py", "index", "--root", str(root), "--serial", serial, "--out", str(out)]
        if built:
            argv += ["--built", str(built)]
        return index_mod.main(argv)

    assert run("9", built_dir, out) == 0
    assert json.loads((out / "index.json").read_text())["serial"] == 9
    assert "serial 9" in capsys.readouterr().out
    # A second run with no built images and no previous index has nothing to
    # publish for the pull apps, so it refuses instead of writing a hole.
    assert run("10", None, tmp_path / "second") == 1
    assert "nothing was built" in capsys.readouterr().out
