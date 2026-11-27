"""Render the diagrams of the listed processes for the process pages (local tools only: mermaid-cli via render.py,
the draw.io desktop CLI under xvfb). Returns {n: {'sequence': svg, 'map': svg}}, both ready to inline."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from bookengine.config import route, site
from bookengine.svg import prepare_map, tag_sequence


def _gen_drawio():
    if str(site().activity_dir) not in sys.path:
        sys.path.insert(0, str(site().activity_dir))
    import gen_drawio
    return gen_drawio


def render_svgs(book) -> dict[int, dict[str, str]]:
    out: dict[int, dict[str, str]] = {}
    with tempfile.TemporaryDirectory(prefix='book-svg-') as tmp:
        tmp = Path(tmp)
        r = subprocess.run([sys.executable, '-I', str(site().render_script), 'svg', str(tmp)],
                           capture_output=True, text=True, encoding='utf-8')
        if r.returncode != 0:
            raise RuntimeError(f'render.py svg failed: {r.stderr[-2000:]}')
        gd = _gen_drawio()
        for n in sorted(book.listed):
            proc = book.processes[n]
            seq = tag_sequence((tmp / f'd{n}.svg').read_text(encoding='utf-8'), n, len(proc.steps))
            spec = next(site().activity_dir.glob(f'd{n}_spec.py'))
            src = tmp / f'map{n}.drawio'
            src.write_text(gd.build(gd.load(spec), link_base=f'{site().base}{route("processes")}{n}/'), encoding='utf-8')
            svg = tmp / f'map{n}.svg'
            e = subprocess.run(['xvfb-run', '-a', 'drawio', '--no-sandbox', '-x', '-f', 'svg', '-o', str(svg), str(src)],
                               capture_output=True, text=True, encoding='utf-8')
            if e.returncode != 0 or not svg.exists():
                raise RuntimeError(f'draw.io export of map {n} failed: {e.stderr[-2000:]}')
            out[n] = {'sequence': seq, 'map': prepare_map(svg.read_text(encoding='utf-8'), n)}
    return out
