"""Task 7. Diagram SVG post-processing: tag sequence arrows with data-step, make map exports inline-ready.

Sequence SVGs come from render.py's `svg` mode (mermaid-cli). A message is one element with class
messageLine0|messageLine1 — a <line> for a normal arrow, a <path> for a self-arrow — and its label's
messageText elements come before it in document order, one per wrapped row. So the k-th message line
is step k, and we count lines, not texts (PLAN.md, Spike results).

Map SVGs come from the draw.io desktop CLI export of a build(m, link_base=...) .drawio. A linked box
exports as <a xlink:href="...#pN-k"> around the shape's <g>; the export also appends a fallback
<a xlink:href="https://www.drawio.com/doc/faq/svg-export-text-problems">, which we strip.
"""
from __future__ import annotations

import math
from pathlib import Path

import re

from bookengine.model import step_id
from bookengine.texts import compiled, t

# a message line: <line ... class="messageLine0"/> for a normal arrow, <path ...> for a self-arrow
_MSG_LINE_RE = re.compile(r'<(?:line|path)\b[^>]*\bclass="(?:messageLine0|messageLine1)"[^>]*>')
_MSG_TEXT_RE = re.compile(r'<text\b[^>]*\bclass="messageText"[^>]*>')


def _anchor_re() -> re.Pattern:
    """draw.io's export of a step link: <a xlink:href="...#<notation.anchor><n>-<k>">."""
    return compiled('svg_anchor', lambda: re.compile(rf'<a xlink:href="([^"]*#{re.escape(t("notation.anchor"))}(\d+)-(\d+))">'))


_FALLBACK_RE = re.compile(
    r'<a [^>]*xlink:href="https://www\.drawio\.com/doc/faq/svg-export-text-problems"[^>]*>.*?</a>', re.S)
_PROLOG_RE = re.compile(r'^(?:\s*<\?xml[^>]*\?>\s*)?(?:\s*<!DOCTYPE[^>]*>\s*)?')


def tag_sequence(svg: str, n: int, steps: int) -> str:
    """Give the k-th message line and its label data-step="<anchor>{n}-{k}" (notation.anchor). Raises ValueError when the
    message count differs from steps."""
    return tag_messages(svg, [step_id(n, k) for k in range(1, steps + 1)])


def tag_messages(svg: str, anchors: list[str]) -> str:
    """Give the k-th message line and its label rows data-step=anchors[k-1] (any sequence diagram: the processes, the
    internal page a2). Raises ValueError when the SVG's message count differs from len(anchors)."""
    events = [(m.start(), m.end(), 'line', m.group(0)) for m in _MSG_LINE_RE.finditer(svg)]
    events += [(m.start(), m.end(), 'text', m.group(0)) for m in _MSG_TEXT_RE.finditer(svg)]
    events.sort()
    inserts, pending, k = [], [], 0
    for _, end, kind, tag in events:
        if kind == 'text':
            pending.append((end, tag))
            continue
        k += 1
        if k > len(anchors):
            raise ValueError(f'more message lines in the SVG than the {len(anchors)} expected')
        attr = f'data-step="{anchors[k - 1]}"'
        inserts.append((end, tag, attr))
        inserts += [(e, t, attr) for e, t in pending]
        pending = []
    if k != len(anchors):
        raise ValueError(f'{k} message lines in the SVG, expected {len(anchors)} steps')
    for end, tag, attr in sorted(inserts, reverse=True):
        at = end - 2 if tag.endswith('/>') else end - 1
        svg = svg[:at] + ' ' + attr + svg[at:]
    return svg


def prepare_map(svg: str, n: int) -> str:
    """Inline-ready map SVG: xlink:href -> href, data-step added from each step link, the draw.io
    fallback anchor stripped, the XML prolog removed. Raises ValueError when no link for process n."""
    out = _PROLOG_RE.sub('', svg, count=1)
    found = False

    def repl(m: re.Match) -> str:
        nonlocal found
        if int(m.group(2)) != n:
            raise ValueError(f'{m.group(1)} is not a link of process {n}')
        found = True
        return f'<a href="{m.group(1)}" data-step="{step_id(int(m.group(2)), int(m.group(3)))}">'

    out = _anchor_re().sub(repl, out)
    if not found:
        raise ValueError(f'no step links for process {n} in the map SVG')
    out = _FALLBACK_RE.sub('', out)
    return out.replace('xlink:href=', 'href=')


# --- diagram pages (design 2026-11-13): a source mermaid SVG inlined beside others, and scheme nodes made clickable ---
# mermaid-cli names every SVG «my-svg» and scopes its <style>, markers and node ids by it, so two inline on one page
# clash: the book's inline copy gets one id per view. Only ids and their uses change, never text: «my-svg» followed
# by a letter or digit is something else (marker ids continue with «_», node ids with «-»).
_MY_SVG = re.compile(r'(?<=id=")my-svg(?![A-Za-z0-9])|(?<=#)my-svg(?![A-Za-z0-9])')
_NODE_G = re.compile(r'(<g class="node[^"]*" id="[^"]*-(?:flowchart|state)-([A-Za-z][A-Za-z0-9_]*)-\d+")')
# a subgraph (cluster) and a sequence participant's top box: refs may name them too (the internal pages, 21.11)
_CLUSTER_G = re.compile(r'(<g class="cluster[^"]*" id="[^"]*-([A-Za-z][A-Za-z0-9_]*)")')
_PARTICIPANT_G = re.compile(r'(<g [^>]*data-et="participant"[^>]*data-id="([A-Za-z][A-Za-z0-9_]*)")')
_VIEW_TAG = re.compile(r' data-(?:step|refs)="[^"]*"')


def rename_svg_id(svg: str, new_id: str) -> str:
    return _MY_SVG.sub(new_id, svg)


def tag_nodes(svg: str, refs: dict[str, list[str]], letter: str) -> str:
    """Give each referenced flowchart or state node, subgraph or sequence participant data-step (its first key's anchor; a click goes there) and data-refs (every
    key's anchor; any of their sections highlights it). Raises ValueError naming ref nodes the SVG doesn't have."""
    from bookengine.model import ref_anchor
    found: set[str] = set()

    def tag(m: re.Match) -> str:
        node = m.group(2)
        if node not in refs:
            return m.group(1)
        found.add(node)
        anchors = [ref_anchor(letter, k) for k in refs[node]]
        return f'{m.group(1)} data-step="{anchors[0]}" data-refs="{" ".join(anchors)}"'

    out = _PARTICIPANT_G.sub(tag, _CLUSTER_G.sub(tag, _NODE_G.sub(tag, svg)))
    missing = sorted(set(refs) - found)
    if missing:
        raise ValueError(f'{letter}: ref lines name nodes the SVG does not have: {", ".join(missing)}')
    return out


def strip_view_tags(svg: str, view_id: str) -> str:
    """The inverse, for the fidelity check: the book's inline copy minus its tags, named back — the source file."""
    return re.sub(rf'(?<=id="){re.escape(view_id)}(?![A-Za-z0-9])|(?<=#){re.escape(view_id)}(?![A-Za-z0-9])',
                  'my-svg', _VIEW_TAG.sub('', svg))


VIEWBOX = re.compile(r'viewBox="[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+[\d.]+"')
WIDTH = re.compile(r'<svg[^>]*\swidth="([\d.]+)(?:px)?"')


def svg_width(path: Path) -> int | None:
    """The SVG's natural width in px (viewBox first, then width), so the page can show a wide figure at a readable size."""
    head = path.read_text(encoding='utf-8', errors='replace')[:4000]
    m = VIEWBOX.search(head) or WIDTH.search(head)
    return math.ceil(float(m.group(1))) if m else None
