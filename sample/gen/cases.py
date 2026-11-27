"""The acceptance cases (sample/sources/cases/*.feature, Gherkin): one Case per scenario. Tags: step tags @P1:2 or
ranges @P3:2–4 / @P3:2-4, screen tags @p3-pot, @wip. A tag line is a line whose every token starts with «@»; tag lines
before «Feature:» apply to every scenario in the file."""
from __future__ import annotations

import re

from bookengine.config import site
from bookengine.model import Case, step_tag

SCREEN_TAG = re.compile(r'@(p\d+-[\w-]+)')


def load_cases() -> list[Case]:
    root = site().source_root
    out: list[Case] = []
    for f in sorted((root / 'cases').glob('*.feature')):
        out += parse_feature(f.read_text(encoding='utf-8'), str(f.relative_to(root)))
    return out


def parse_feature(text: str, file: str) -> list[Case]:
    feature_tags: list[str] = []
    pending: list[str] = []
    cases: list[Case] = []
    title, tags, block = None, [], []

    def flush() -> None:
        nonlocal title, tags, block
        if title is not None:
            while block and not block[-1].strip():
                block.pop()
            cases.append(_case(file, title, tags + feature_tags, '\n'.join(block)))
        title, tags, block = None, [], []

    for line in text.splitlines():
        s = line.strip()
        if s and all(tok.startswith('@') for tok in s.split()):
            flush()
            pending.extend(s.split())
        elif s.startswith('Feature:'):
            feature_tags, pending = pending, []
        elif s.startswith(('Scenario:', 'Scenario Outline:')):
            flush()
            title, tags, pending, block = s.partition(':')[2].strip(), pending, [], [line]
        elif title is not None:
            block.append(line)
    flush()
    return cases


def _case(file: str, title: str, tags: list[str], text: str) -> Case:
    steps: set[tuple[int, int]] = set()
    screens: list[str] = []
    for tag in tags:
        m = step_tag().fullmatch(tag)
        if m:
            a = int(m[2])
            steps.update((int(m[1]), k) for k in range(a, (int(m[3]) if m[3] else a) + 1))
            continue
        m = SCREEN_TAG.fullmatch(tag)
        if m and m[1] not in screens:
            screens.append(m[1])
    return Case(file=file, title=title, steps=sorted(steps), screens=screens, text=text, tags=list(tags),
                wip='@wip' in tags)
