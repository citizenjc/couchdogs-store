"""Checks every app before CI builds anything.

The rules are the runner's own: a recipe is parsed by vendor/recipes.py (the
exact module the runner runs), so an unknown key or a misspelled value is
refused here instead of on a host at install time. On top of that, the store's
layout has to hold: the folder names the app, the recipe's icon is a file in
that folder, the image is ours (couchdogs-<id>:local, built from this repo)
and the store block names the same folder (ADR 0030).

Every problem is one line, and any problem fails the run.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor"))

import recipes  # noqa: E402


def app_folders(root: Path) -> list[Path]:
    apps = root / "apps"
    if not apps.is_dir():
        return []
    return sorted(p for p in apps.iterdir() if p.is_dir())


def problems(root: Path = ROOT) -> list[str]:
    """One line per problem; an empty list means every app is well formed."""
    lines: list[str] = []
    for folder in app_folders(root):
        where = folder.relative_to(root).as_posix()
        recipe_file = folder / "recipe.yaml"
        if not recipe_file.is_file():
            lines.append(f"{where}: no recipe.yaml")
            continue
        try:
            recipe = recipes.parse_recipe(recipe_file.read_text(), f"{where}/recipe.yaml")
        except recipes.RecipeError as e:
            lines.append(str(e))
            continue
        lines += recipes.policy_errors(recipe)

        # The folder is the app's id: CI builds apps/<id>/image into
        # couchdogs-app-<id>, and the runner installs it as <id>.
        if folder.name != recipe.id:
            lines.append(f"{where}: folder name must be the recipe's id {recipe.id!r}")

        icon = Path(recipe.icon)
        if not recipe.icon:
            lines.append(f"{where}/recipe.yaml: no icon")
        elif icon.name != recipe.icon:
            lines.append(f"{where}/recipe.yaml: icon {recipe.icon!r} must be a file name in {where}/")
        elif not (folder / icon).is_file():
            lines.append(f"{where}/recipe.yaml: icon {recipe.icon!r} is not in {where}/")

        ours = f"couchdogs-{recipe.id}:local"
        if recipe.image != ours:
            lines.append(f"{where}/recipe.yaml: image must be {ours!r}, got {recipe.image!r}")

        if recipe.store is None:
            lines.append(f"{where}/recipe.yaml: no store block, so the store cannot list this app")
        elif recipe.store.build != recipe.id:
            lines.append(f"{where}/recipe.yaml: store.build must be {recipe.id!r}, got {recipe.store.build!r}")

        if not (folder / "image" / "Dockerfile").is_file():
            lines.append(f"{where}: no image/Dockerfile (the image is built from {where}/image/)")
    return lines


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else ROOT
    lines = problems(root)
    for line in lines:
        print(line)
    if lines:
        return 1
    print(f"apps: {len(app_folders(root))} recipes match the runner's rules")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
