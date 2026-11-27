"""Figures under a process diagram: inside a «## Process N.» section, after its diagram, a paragraph opening with a
bold title («**Pot sizes.** …») followed by image lines or a table. A plain paragraph right under an image is its
note. The book shows the source files byte for byte."""
from __future__ import annotations

import re
from pathlib import Path

from bookengine.model import Figure, FigureBlock, Table
from sample.gen.seq import SECTION

IMG = re.compile(r'^!\[([^\]]*)\]\(([^)\s]+)\)\s*$')
LEAD = re.compile(r'^\*\*([^*]+?)\.?\*\*\s*(?:[—–]\s*)?(.*)$')   # «**Title.** …» or «**Title** — …»
LINK = re.compile(r'\[([^\]]+)\]\([^)]+\)')
OTHER_SECTION = re.compile(r'^## ')


def _cells(line: str) -> list[str]:
    return [LINK.sub(r'\1', c).strip() for c in line.strip().strip('|').split('|')]


def section_text(path: Path, n: int) -> str:
    """The whole «## Process n.» section, its diagram's notes included (the norms its figures may cite)."""
    out, on = [], False
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('## '):
            m = SECTION.match(line)
            on = bool(m) and int(m.group(1)) == n
            continue
        if on:
            out.append(line)
    return '\n'.join(out)


def parse_figures(path: Path) -> dict[int, FigureBlock]:
    """Process → its figure block: the first bold lead after the diagram titles it; its images and tables follow."""
    out: dict[int, FigureBlock] = {}
    n: int | None = None
    seen_fence = False
    lead: tuple[str, str] | None = None
    last: Figure | None = None
    table: Table | None = None
    fenced = False

    def block() -> FigureBlock:
        return out.setdefault(n, FigureBlock(title=lead[0], lead=lead[1]) if lead else FigureBlock(title='Figures', lead=''))

    for line in path.read_text(encoding='utf-8').splitlines():
        if line.lstrip().startswith('```'):
            fenced, last, table = not fenced, None, None
            seen_fence = True
            continue
        if fenced:
            continue
        m = SECTION.match(line)
        if m or OTHER_SECTION.match(line):
            n = int(m.group(1)) if m else None
            seen_fence, lead, last, table = False, None, None, None
            continue
        if n is None or not seen_fence or not line.strip():
            continue
        if line.lstrip().startswith('|'):
            if table is None:
                if lead is None:
                    continue
                table = Table(title=lead[0], lead=lead[1], header=_cells(line))
                block().tables.append(table)
                lead = None
            elif not set(line.replace('|', '').strip()) <= set('-: '):
                table.rows.append(_cells(line))
            continue
        table = None
        b = LEAD.match(line)
        if b:
            lead, last = (b.group(1).strip(), LINK.sub(r'\1', b.group(2)).strip()), None
            continue
        i = IMG.match(line)
        if not i:
            if last is not None and last.note is None:
                last.note = LINK.sub(r'\1', line).strip()
            last = None
            continue
        src = (path.parent / i.group(2)).resolve()
        if not src.is_file():
            raise ValueError(f'{path}: Process {n}: image file missing: {i.group(2)}')
        last = Figure(alt=i.group(1), src=src, name=f'd{n}-{src.name}')
        block().figures.append(last)
    return out
