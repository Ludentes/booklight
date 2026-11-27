"""sample/sources/processes.md → Process objects: «## Process N. Title» sections, each with one mermaid
sequenceDiagram. Arrows (any Mermaid message arrow), actors and notes follow the docs book's rule: every line holding ->> or -->>
is a step, in source order, inside alt/else/loop/opt too; every Mermaid message arrow counts (->>, ->, -x, -) and their
dashed forms), and a line that looks like a message but doesn't parse stops the build, naming the file and line. A Note before the first arrow or right after a `rect` line
opens a block and belongs to no step. The story above the diagram is a blockquote («> …»)."""
from __future__ import annotations

import re
from pathlib import Path

from bookengine.model import Mark, Process, Step

SECTION = re.compile(r'^## Process (\d+)\.\s*(.*)$')
OTHER_SECTION = re.compile(r'^## ')
ACTOR = re.compile(r'^\s*(?:actor|participant)\s+(\w+)\s+as\s+(.+?)\s*$')
# every Mermaid message arrow: ->> -->> (arrowhead), -> --> (none), -x --x (cross), -) --) (async); longest first
ARROW_TOKEN = r'(?:-->>|->>|--x|-x|--\)|-\)|-->|->)'
ARROW = re.compile(rf'^\s*([A-Za-z0-9_]+)\s*({ARROW_TOKEN})\s*([A-Za-z0-9_]+)\s*:\s?(.*)$')
LOOKS_LIKE_ARROW = re.compile(ARROW_TOKEN)
KEYWORD = re.compile(r'^\s*(?:%%|Note\b|participant\b|actor\b|autonumber\b|alt\b|else\b|opt\b|loop\b|par\b|and\b|'
                     r'critical\b|break\b|rect\b|end\b|activate\b|deactivate\b|box\b|sequenceDiagram\b)')
NOTE = re.compile(r'^\s*Note\s+(?:over|left of|right of)\s+[^:]+:(.*)$')
# the sample's own marker words, written in the arrow text or its notes
MARKERS: tuple[tuple[str, Mark], ...] = (('[not implemented]', 'not-in-demo'), ('[later]', '2027'),
                                         ('[project]', 'project'), ('differs in the implementation', 'demo-differs'))


def marks(text: str, notes: list[str]) -> set[Mark]:
    hay = (text + '\n' + '\n'.join(notes)).lower()
    return {mark for word, mark in MARKERS if word in hay} or {'target'}


def parse_processes(path: Path) -> dict[int, Process]:
    processes: dict[int, Process] = {}
    proc: Process | None = None
    last: Step | None = None
    prev = ''
    fenced = False
    for i, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        m = SECTION.match(line)
        if m:
            proc = processes[int(m.group(1))] = Process(n=int(m.group(1)), title=m.group(2).strip(), actors={}, steps=[])
            last, prev = None, ''
            continue
        if OTHER_SECTION.match(line):
            proc = None
            continue
        if proc is None:
            continue
        if line.lstrip().startswith('```'):
            fenced = not fenced
            continue
        before, prev = prev, (line if line.strip() else prev)
        a = ACTOR.match(line)
        if a:
            proc.actors[a.group(1)] = a.group(2)
            continue
        head = line.split(':', 1)[0]
        if fenced and not KEYWORD.match(line) and LOOKS_LIKE_ARROW.search(head):
            ar = ARROW.match(line)
            if not ar:
                raise ValueError(f'{path}:{i}: not a message line («A->>B: text»): {line.strip()!r}')
            last = Step(process=proc.n, n=len(proc.steps) + 1, frm=ar.group(1), to=ar.group(3), text=ar.group(4))
            proc.steps.append(last)
            continue
        n = NOTE.match(line)
        if n:
            if last is None or before.lstrip().startswith('rect'):
                proc.lead_notes.append((len(proc.steps) + 1, n.group(1).strip()))
            else:
                last.notes.append(n.group(1).strip())
    for proc in processes.values():
        for step in proc.steps:
            step.marks = marks(step.text, step.notes)
    return processes


def scenario_for(path: Path, n: int) -> str | None:
    """The blockquote lines between «## Process n.» and its diagram, unquoted; None when there are none."""
    out, on = [], False
    for line in path.read_text(encoding='utf-8').splitlines():
        m = SECTION.match(line)
        if m or OTHER_SECTION.match(line):
            on = bool(m) and int(m.group(1)) == n
            continue
        if on and line.lstrip().startswith('```'):
            break
        if on and line.startswith('>'):
            out.append(line[1:].strip())
    return '\n'.join(out).strip() or None
