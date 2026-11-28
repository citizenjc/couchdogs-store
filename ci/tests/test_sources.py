"""apps/<id>/image must hash exactly as app_sources.json records.

An installed image carries couchdogs.source=<hash of the base and the app's
image folder>, and the runner offers an update when the index's source differs
from it. The recorded apps' folders must keep the same file names and bytes:
one changed byte here would publish an image that every host with the app
would be told to reinstall, for files it already runs.

The expected numbers in app_sources.json are each app's recorded source,
computed with this repo's own vendor/catalogue.py (the checker and the labelled
build share one scheme). They started from Couchdogs' stack/images at the move
commit and change only with a deliberate edit to an image folder or vendor/base.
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
def test_app_image_matches_the_recorded_source(app):
    assert source.source_hash(REPO, app) == RECORDED["sources"][app]


def test_every_app_is_recorded():
    assert set(source.app_ids(REPO)) == set(RECORDED["sources"])
