"""The shared norms library (sample/sources/activity/norms_lib.py): key → Norm. Loaded by path, never cached as a
module, so a temp copy of the sample reads its own library."""
from __future__ import annotations

import importlib.util

from bookengine.config import site
from bookengine.model import Norm


def load_norms() -> dict[str, Norm]:
    path = site().activity_dir / 'norms_lib.py'
    spec = importlib.util.spec_from_file_location('sample_norms_lib', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {k: Norm(key=k, title=title, meaning=meaning, url=url) for k, (title, meaning, url) in mod.NORMS.items()}


def all_norm_keys() -> set[str]:
    """The shared library's keys plus every map spec's own NORMS (what the book's norm pages will hold)."""
    from sample.gen.maps import gen_drawio
    keys = set(load_norms())
    for spec in sorted(site().activity_dir.glob('d*_spec.py')):
        keys |= set(getattr(gen_drawio().load(spec), 'NORMS', {}))
    return keys
