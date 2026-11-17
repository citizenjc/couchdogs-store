"""The lint refuses what would install wrong or not at all.

Each test starts from a real app's recipe and changes one thing, so a rule that
stops firing shows up here rather than on a host.
"""
from pathlib import Path

import pytest

import lint
from conftest import REPO

RECIPE = (REPO / "apps/plex/recipe.yaml").read_text()
ICON = "plex.png"


def make_app(root: Path, recipe: str = RECIPE, icon: str | None = ICON, folder: str = "plex") -> Path:
    app = root / "apps" / folder
    (app / "image").mkdir(parents=True)
    (app / "recipe.yaml").write_text(recipe)
    (app / "image" / "Dockerfile").write_text("FROM couchdogs-base:local\n")
    if icon:
        # Name used in the recipe, so a renamed folder still finds its icon.
        name = recipe.split("icon: ", 1)[1].splitlines()[0].strip() if "icon: " in recipe else icon
        (app / name).parent.mkdir(parents=True, exist_ok=True)
        (app / name).write_text("<svg/>")
    return app


def test_a_real_app_is_clean(tmp_path):
    make_app(tmp_path)
    assert lint.problems(tmp_path) == []


def test_unknown_key_is_the_parser_error(tmp_path):
    make_app(tmp_path, RECIPE.replace("mem_limit: 2g", "mem_limit: 2g\nprivileged: true"))
    lines = lint.problems(tmp_path)
    assert lines == ["apps/plex/recipe.yaml: unknown key(s) privileged"]


def test_security_without_why(tmp_path):
    recipe = RECIPE.replace(
        '  why: "Plex runs in Flatpak\'s bwrap sandbox, which needs user namespaces and its own /proc"\n', "")
    make_app(tmp_path, recipe)
    lines = lint.problems(tmp_path)
    assert len(lines) == 1 and "without a why line" in lines[0]


def test_folder_must_name_the_id(tmp_path):
    make_app(tmp_path, folder="plex-htpc")
    lines = lint.problems(tmp_path)
    assert lines == ["apps/plex-htpc: folder name must be the recipe's id 'plex'"]


def test_icon_must_be_in_the_folder(tmp_path):
    app = make_app(tmp_path)
    (app / ICON).unlink()
    lines = lint.problems(tmp_path)
    assert lines == ["apps/plex/recipe.yaml: icon 'plex.png' is not in apps/plex/"]


def test_icon_must_be_a_bare_file_name(tmp_path):
    make_app(tmp_path, RECIPE.replace("icon: plex.png", "icon: icons/plex.png"))
    lines = lint.problems(tmp_path)
    assert lines == ["apps/plex/recipe.yaml: icon 'icons/plex.png' must be a file name in apps/plex/"]


def renamed() -> str:
    """A recipe whose id, folder and image disagree, but that the parser takes.

    The parser only ties store.build to the image's name, so an id that was
    renamed while the image name stayed behind gets past it.
    """
    return RECIPE.replace("id: plex", "id: plex-htpc")


def test_image_must_be_ours(tmp_path):
    make_app(tmp_path, renamed(), folder="plex-htpc")
    lines = lint.problems(tmp_path)
    assert "apps/plex-htpc/recipe.yaml: image must be 'couchdogs-plex-htpc:local', got 'couchdogs-plex:local'" in lines


def test_store_block_is_required(tmp_path):
    recipe = RECIPE.split("# The TV's Store card")[0]
    make_app(tmp_path, recipe)
    lines = lint.problems(tmp_path)
    assert lines == ["apps/plex/recipe.yaml: no store block, so the store cannot list this app"]


def test_store_build_must_be_the_id(tmp_path):
    make_app(tmp_path, renamed(), folder="plex-htpc")
    lines = lint.problems(tmp_path)
    assert "apps/plex-htpc/recipe.yaml: store.build must be 'plex-htpc', got 'plex'" in lines


def test_a_digest_pinned_image_is_refused(tmp_path):
    # A registry image has no build here, so the store would have nothing to
    # publish: refuse it rather than list an app that can never install.
    recipe = RECIPE.replace("build: plex\n", "")
    recipe = recipe.replace("couchdogs-plex:local", "plexinc/pms-docker@sha256:" + "0" * 64)
    make_app(tmp_path, recipe)
    lines = lint.problems(tmp_path)
    assert "apps/plex/recipe.yaml: image must be 'couchdogs-plex:local', got 'plexinc/pms-docker@sha256:" + "0" * 64 + "'" in lines


def test_image_folder_must_be_buildable(tmp_path):
    app = make_app(tmp_path)
    (app / "image" / "Dockerfile").unlink()
    lines = lint.problems(tmp_path)
    assert lines == ["apps/plex: no image/Dockerfile (the image is built from apps/plex/image/)"]


def test_a_folder_without_a_recipe_is_a_problem(tmp_path):
    (tmp_path / "apps/empty").mkdir(parents=True)
    assert lint.problems(tmp_path) == ["apps/empty: no recipe.yaml"]


def test_main_exits_non_zero_with_one_line_per_problem(tmp_path, capsys):
    app = make_app(tmp_path)
    (app / ICON).unlink()
    (app / "image" / "Dockerfile").unlink()
    assert lint.main(["lint", str(tmp_path)]) == 1
    assert len(capsys.readouterr().out.strip().splitlines()) == 2


@pytest.mark.parametrize("app", sorted(p.name for p in (REPO / "apps").iterdir() if p.is_dir()))
def test_every_app_in_this_repo_passes(app):
    prefixes = (f"apps/{app}/", f"apps/{app}:")
    lines = [line for line in lint.problems(REPO) if line.startswith(prefixes)]
    assert lines == []
