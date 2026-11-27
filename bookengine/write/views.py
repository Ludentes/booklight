"""Views for the diagram pane (design 2026-11-13, «Pages and URLs»): one list per page, any kind.

A view: {"id", "label", "kind": "sequence"|"activity"|"mermaid"|"image", "svg": str|None, "href": str|None,
         "pack": str|None, "zoom": 0.5|"fit"}.
- sequence / activity: the process's own tagged SVGs, as before.
- mermaid: a source figure with an SVG beside its PNG, inlined with its id renamed per view (svg.rename_svg_id) and,
  for a scheme map, its referenced nodes tagged (svg.tag_nodes). The file itself is copied to public/fig/ byte for
  byte (`href`, figures.full_size; `pack` is the source path a dist check compares against).
- image: a PNG-only figure, shown as <img>.
"""
from __future__ import annotations

import re
import shutil

from bookengine.config import site
from bookengine.model import Figure
from bookengine.svg import rename_svg_id, tag_nodes
from bookengine.texts import t


def view_id(f: Figure) -> str:
    """'fig-' + the published name without its extension, safe as an HTML id and a CSS selector."""
    return 'fig-' + re.sub(r'[^A-Za-z0-9_-]', '-', f.name.rsplit('.', 1)[0])


def figure_view(f: Figure, svg_prefix: str, *, vid: str | None = None,
                refs: dict[str, list[str]] | None = None, letter: str = '') -> dict:
    site().public_fig.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(f.src, site().public_fig / f.name)
    vid = vid or view_id(f)
    view = {'id': vid, 'label': f.alt, 'kind': 'image', 'svg': None, 'href': f'/fig/{f.name}',
            'pack': str(f.src.relative_to(site().source_root)), 'zoom': 'fit'}
    if f.src.suffix == '.svg':
        svg = rename_svg_id(f.src.read_text(encoding='utf-8'), f'{svg_prefix}-{vid}')
        if refs:
            svg = tag_nodes(svg, refs, letter)
        view.update(kind='mermaid', svg=svg)
    return view


def process_views(n: int, svgs: dict[str, str], figures: list[Figure]) -> list[dict]:
    seq = {'id': 'sequence', 'label': t('views.sequence'), 'kind': 'sequence', 'svg': svgs.get('sequence', ''),
           'href': None, 'pack': None, 'zoom': 0.5}
    act = {'id': 'map', 'label': t('views.activity'), 'kind': 'activity', 'svg': svgs.get('map', ''),
           'href': None, 'pack': None, 'zoom': 'fit'}
    # the activity diagram is the default view where the process has one; the pane opens on the first view
    views = [act, seq] if act['svg'] else [seq, act]
    from bookengine.write.figure_sections import fig_letter, figure_refs
    out = []
    for f in figures:
        refs, _ = figure_refs(f)   # figures with ref lines: their commentary's nodes tagged (Task 8b)
        out.append(figure_view(f, f'v{n}', refs=refs or None, letter=fig_letter(f)))
    return views + out
