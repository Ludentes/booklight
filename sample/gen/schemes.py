"""Schemes in processes.md: a section «## Scheme <letter>. <title>» holds a bold-lead paragraph, image lines and their
notes. The first image whose .mmd beside it carries ref lines («%% ref <node id> <key>») is the scheme's map: its nodes
become clickable elements with commentary (sample/prose/scheme-<letter>.md, «## K:pantry»)."""
from __future__ import annotations

import re
from pathlib import Path

from bookengine.mmd import node_labels, parse_refs
from bookengine.model import Figure, Scheme
from sample.gen.figures import IMG, LEAD, LINK
from sample.gen.paths import SCHEME_SLUGS
from sample.gen.seq import SECTION as P_SECTION

SECTION = re.compile(r'^## Scheme ([A-Z])\.\s*(.*)$')
OTHER_SECTION = re.compile(r'^## ')


def parse_schemes(path: Path) -> dict[str, Scheme]:
    out: dict[str, Scheme] = {}
    cur: Scheme | None = None
    last: Figure | None = None
    notes: list[str] = []
    fenced = False
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.lstrip().startswith('```'):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = SECTION.match(line)
        if m or OTHER_SECTION.match(line):
            if cur is not None:
                cur.notes = '\n'.join(notes)
            cur, last, notes = None, None, []
            if m:
                letter = m.group(1)
                if letter not in SCHEME_SLUGS:
                    raise ValueError(f'{path}: «Scheme {letter}» — no slug for this letter (sample/gen/paths.py)')
                cur = out[letter] = Scheme(letter=letter, slug=SCHEME_SLUGS[letter], title=m.group(2).strip(), lead='')
            continue
        if cur is None or not line.strip():
            continue
        b = LEAD.match(line)
        if b and not cur.lead:
            cur.lead = LINK.sub(r'\1', b.group(2)).strip()
            notes.append(cur.lead)
            continue
        i = IMG.match(line)
        if not i:
            text = LINK.sub(r'\1', line).strip()
            notes.append(text)
            if last is not None and last.note is None:
                last.note = text
            last = None
            continue
        src = (path.parent / i.group(2)).resolve()
        if not src.is_file():
            raise ValueError(f'{path}: Scheme {cur.letter}: image file missing: {i.group(2)}')
        last = Figure(alt=i.group(1), src=src, name=f'scheme-{cur.slug}-{src.name}')
        cur.figures.append(last)
        mmd = src.with_suffix('.mmd')
        if cur.map_index is None and mmd.is_file():
            text = mmd.read_text(encoding='utf-8')
            refs = parse_refs(text)
            if refs:
                cur.map_index = len(cur.figures) - 1
                cur.refs, cur.labels = refs, node_labels(text)
    if cur is not None:
        cur.notes = '\n'.join(notes)
    return out


def parse_pointers(path: Path) -> dict[int, tuple[str, str]]:
    """Process → (title, lead) of the bold-lead line between «## Process N.» and its diagram: it points at a scheme
    («**Scheme K before process 2.** …») and the page shows it as a card linking the scheme."""
    out: dict[int, tuple[str, str]] = {}
    n: int | None = None
    for line in path.read_text(encoding='utf-8').splitlines():
        m = P_SECTION.match(line)
        if m:
            n = int(m.group(1))
            continue
        if OTHER_SECTION.match(line) or line.lstrip().startswith('```'):
            n = None
            continue
        b = LEAD.match(line) if n is not None else None
        if b and n not in out:
            out[n] = (b.group(1).strip(), LINK.sub(r'\1', b.group(2)).strip())
    return out
