"""`couchdogs.source` for an app: the label the runner compares (ADR 0030).

The label is catalogue.hash_folders over the base folder and the app's image
folder, named "base" and the app id, so it does not depend on where the
folders live. The store computes it here for the recipe's index entry and for
the image's label, and the runner computes the same number from its own base
image plus the cached build folder.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor"))

import catalogue  # noqa: E402


def app_ids(root: Path = ROOT) -> list[str]:
    """Every app in the repo: a folder with a recipe.yaml."""
    return sorted(p.name for p in (root / "apps").iterdir() if (p / "recipe.yaml").is_file())


def source_hash(root: Path, app: str) -> str:
    return catalogue.hash_folders([
        (catalogue.BASE, root / "vendor" / "base"),
        (app, root / "apps" / app / "image"),
    ])


def sources(root: Path = ROOT) -> dict[str, str]:
    return {app: source_hash(root, app) for app in app_ids(root)}


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else ROOT
    print(json.dumps(sources(root), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
