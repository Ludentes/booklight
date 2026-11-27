"""Fixtures and helpers for the sample's tests (tests/sample/): a second conftest.py there would shadow tests/conftest.py
(tests/ is not a package). The fixtures configure the borscht Site and restore the unit Site afterwards."""
import shutil
from pathlib import Path

import pytest

from bookengine import config
from sample.gen.paths import REPO, configure_sample


@pytest.fixture
def sample():
    before = config.site()
    configure_sample()
    yield REPO
    config.configure(before)


@pytest.fixture
def sample_copy(tmp_path):
    """A temp repo holding a copy of sample/, configured as the Site; for mutations."""
    before = config.site()
    shutil.copytree(REPO / 'sample', tmp_path / 'sample', ignore=shutil.ignore_patterns('__pycache__'))
    configure_sample(tmp_path)
    yield tmp_path
    config.configure(before)




def edit(path: Path, old: str, new: str) -> None:
    s = path.read_text(encoding='utf-8')
    assert old in s, f'{old!r} not in {path}'
    path.write_text(s.replace(old, new, 1), encoding='utf-8')
