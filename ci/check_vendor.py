"""Fails when vendor/ is not exactly what sync-vendor.sh recorded.

vendor/ is the runner's own code and base image (ADR 0030): editing it here
would check recipes with rules the runner does not have, or label images with
a hash the runner will never compute for the same files. Changes belong in
Couchdogs, then a fresh `ci/sync-vendor.sh` with the new commit.
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"
SOURCES = VENDOR / "SOURCES"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def recorded() -> dict[str, str]:
    """The SOURCES lines as {relative path: sha256}."""
    entries: dict[str, str] = {}
    for number, line in enumerate(SOURCES.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        digest, _, path = line.partition("  ")
        if len(digest) != 64 or not path:
            raise ValueError(f"{SOURCES.relative_to(ROOT)}:{number}: expected '<sha256>  <path>', got {line!r}")
        entries[path] = digest
    return entries


def problems() -> list[str]:
    if not SOURCES.is_file():
        return [f"{SOURCES.relative_to(ROOT)} is missing: run ci/sync-vendor.sh"]
    try:
        entries = recorded()
    except ValueError as e:
        return [str(e)]
    lines = []
    for path, digest in sorted(entries.items()):
        file = ROOT / path
        if not file.is_file():
            lines.append(f"{path}: vendored file is missing")
        elif sha256(file) != digest:
            lines.append(f"{path}: differs from SOURCES (edited here? change it in Couchdogs and re-sync)")
    # A file added to vendor/ by hand would not be in SOURCES, and would be
    # copied into every image build without anyone reviewing it. __pycache__ is
    # written by running the scripts and is not part of the vendored source.
    known = set(entries) | {SOURCES.relative_to(ROOT).as_posix()}
    for file in sorted(VENDOR.rglob("*")):
        rel = file.relative_to(ROOT).as_posix()
        if "__pycache__" in file.parts:
            continue
        if file.is_file() and rel not in known:
            lines.append(f"{rel}: not in SOURCES (added by hand? re-sync instead)")
    return lines


def base_ref() -> str:
    path = ROOT / "BASE_REF"
    return path.read_text().strip() if path.is_file() else "missing"


def main() -> int:
    lines = problems()
    for line in lines:
        print(line)
    if lines:
        print(f"vendor/: {len(lines)} problem(s); BASE_REF is {base_ref()}")
        return 1
    print(f"vendor/: {len(recorded())} files match SOURCES, base {base_ref()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
