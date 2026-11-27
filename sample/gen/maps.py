"""The activity-map specs (sample/sources/activity/dN_spec.py), loaded through gen_drawio.load, as the engine's model
reads them (the shape of the docs book's MapSpec)."""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field

from bookengine.config import site

_STEP = re.compile(r'^(\d+)')
_NAMED = re.compile(r'\(steps\s+(\d+)\s*[–-]\s*(\d+)\)|\(step\s+(\d+)\)')   # «(steps 2–3)», «(step 7)»


@dataclass
class Box:
    id: str
    text: str
    actor: str | None
    norms: list[str]
    ref: str | None
    kind: str | None
    phase: int
    step: int | None
    covers: set[int] = field(default_factory=set)
    link: str | None = None


@dataclass
class MapSpec:
    n: int
    title: str
    out: str
    boxes: list[Box]
    edges: list[tuple[str, str, str]]
    panel: tuple[str, list[str]]
    norms: dict[str, tuple[str, str, str]] = field(default_factory=dict)


def gen_drawio():
    d = str(site().activity_dir)
    if d not in sys.path:
        sys.path.insert(0, d)
    import gen_drawio as gd
    return gd


def load_map(n: int) -> MapSpec:
    m = gen_drawio().load(site().activity_dir / f'd{n}_spec.py')
    boxes = []
    for phase, p in enumerate(m.PHASES):
        for st in p['steps']:
            sm = _STEP.match(st['id'])
            step = int(sm.group(1)) if sm else None
            covers = set()
            for g in _NAMED.finditer(st['text']):
                covers.update(range(int(g.group(1)), int(g.group(2)) + 1) if g.group(2) else {int(g.group(3))})
            if step is not None:
                covers.add(step)
            boxes.append(Box(id=st['id'], text=st['text'], actor=st.get('actor'), norms=list(st.get('norms', [])),
                             ref=st.get('ref'), kind=st.get('kind'), phase=phase, step=step, covers=covers,
                             link=st.get('link')))
    return MapSpec(n=n, title=m.TITLE, out=m.OUT, boxes=boxes, edges=[tuple(e[:3]) for e in m.EDGES],
                   panel=getattr(m, 'PANEL', None) or ('', []), norms=dict(getattr(m, 'NORMS', {})))
