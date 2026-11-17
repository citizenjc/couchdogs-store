"""apps/<id>/image must hash exactly as Couchdogs' stack/images/<id> did.

An installed image carries couchdogs.source=<hash of the base and the app's
image folder>, and the runner offers an update when the index's source differs
from it. The five apps came from Couchdogs, so their folders must keep the
same file names and bytes: one changed byte here would publish an image that
every host with the app would be told to reinstall, for files it already runs.

The expected numbers in app_sources.json are catalogue.source_hash over
Couchdogs' stack/images at the move commit, computed with this repo's own
vendor/catalogue.py (the checker and the labelled build share one scheme).
"""
import json
from pathlib import Path

import pytest

import source
from conftest import REPO

RECORDED = json.loads((Path(__file__).parent / "app_sources.json").read_text())


def test_recorded_base_is_the_vendored_one():
    # A vendor/ re-sync moves the base the hash covers, so the numbers above
    # have to be re-recorded at the same time, deliberately.
    assert (REPO / "BASE_REF").read_text().strip() == RECORDED["base_ref"]


@pytest.mark.parametrize("app", sorted(RECORDED["sources"]))
def test_app_image_hashes_like_couchdogs(app):
    assert source.source_hash(REPO, app) == RECORDED["sources"][app]


def test_every_app_is_recorded():
    assert set(source.app_ids(REPO)) == set(RECORDED["sources"])
