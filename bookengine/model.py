"""The book's model: every source is read into these types, joined once, and checked before anything is written.

Shared interface for all generator tasks (book/PLAN.md, *Shared interfaces*). Change a field here only together
with every reader and writer that uses it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from bookengine.texts import compiled, t, words

Mark = Literal['target', 'demo-differs', 'not-in-demo', '2027', 'project']
def basis_markers() -> tuple[str, ...]:
    """The words a map box names as a step's basis when no norm applies (notation.basis_markers)."""
    return words('notation.basis_markers')


def step_id(p: int, n: int) -> str:
    """Anchor and data-step id: step 18 of process 3 -> notation.anchor + '3-18' ('p3-18'). Shown as step_label."""
    return f"{t('notation.anchor')}{p}-{n}"


def step_label(p: int, n: int) -> str:
    return f"{t('notation.process')}{p}:{n}"


def ref_label(letter: str, key: str) -> str:
    """A scheme element as readers cite it: ('I', 'F-A2') -> «I:F-A2» (design 2026-11-13, «References»)."""
    return f'{letter}:{key}'


def ref_anchor(letter: str, key: str) -> str:
    """Its anchor and data-step id: the label lowercased, «:» -> «-»: ('I', 'F-A2') -> 'i-f-a2'."""
    return f'{letter}-{key}'.lower()


@dataclass
class Step:
    process: int
    n: int                      # numbered arrow: 1-based, source order
    frm: str                    # participant alias as in the source
    to: str
    text: str                   # arrow label verbatim (may contain «», <, {, &)
    notes: list[str] = field(default_factory=list)   # Note lines after this arrow, before the next one
    marks: set[Mark] = field(default_factory=set)
    norms: list[str] = field(default_factory=list)   # norms_lib keys, from map boxes covering this step
    basis: list[str] = field(default_factory=list)   # BASIS_MARKERS found on those boxes
    boxes: list[str] = field(default_factory=list)   # map box ids covering this step ('18', '18a')
    scheme_norms: list[str] = field(default_factory=list)   # norms of a scheme box covering the step: allowed in its text, not required


@dataclass
class Process:
    n: int
    title: str                  # from the «## <diagram> N. <title>» heading
    actors: dict[str, str]      # alias -> display name, in declaration order
    steps: list[Step]
    scenario: str | None = None  # 02 scenario text; None for processes without one
    lead_notes: list[tuple[int, str]] = field(default_factory=list)  # (n of the step it precedes, text): a Note that opens a
    # block — before the diagram's first arrow, or right after a `rect` line. It belongs to no step and gives no step a mark.


@dataclass
class Norm:
    key: str
    title: str                  # citation as shown («Kitchen Safety Code, section 4»)
    meaning: str
    url: str
    steps: list[tuple[int, int]] = field(default_factory=list)   # (process, step) citing it


@dataclass
class Case:
    file: str                   # path in the implementation repo at the pinned sha
    title: str                  # scenario title
    steps: list[tuple[int, int]]
    screens: list[str]
    text: str = ''              # the scenario's Gherkin text, without trailing comment or blank lines
    tags: list[str] = field(default_factory=list)   # every tag on the scenario, its own and the feature's
    wip: bool = False           # tagged @wip: red or unbuilt — shown as «not built yet», never counted as coverage


@dataclass
class Book:
    processes: dict[int, Process]
    norms: dict[str, Norm]
    cases: list[Case]
    listed: set[int]
    demo_sha: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # processes held to the full checks (book/listed.txt). listed ⊇ strict: the rest of listed are drafts
    # (book/drafts.txt) — published with their diagrams, gaps shown on the page, findings stay warnings (09.11)
    strict: set[int] | None = None   # None: every listed process is strict (the safe default)
    catalog: list = field(default_factory=list)   # prose/processes.tsv rows of listed processes (gen/catalog.py)
    element_no_text: list[str] = field(default_factory=list)   # scheme/figure elements without text: what --strict-text promotes

    def __post_init__(self):
        if self.strict is None:
            self.strict = set(self.listed)


def _merged_norms(norms: dict[str, Norm],
                  spec_norms: dict[str, tuple[str, str, str]]) -> dict[str, Norm]:
    """all_norms(n) semantics on in-memory inputs: the shared lib plus a spec's own NORMS,
    the spec winning on a clash. Resolution is per process, never the shared lib alone."""
    merged = dict(norms)
    merged.update({key: Norm(key=key, title=title, meaning=meaning, url=url)
                   for key, (title, meaning, url) in spec_norms.items()})
    return merged


def join(processes: dict[int, Process], maps: dict[int, 'MapSpec'],
         norms: dict[str, Norm], cases: list[Case],
         listed: set[int], sha: str, strict: set[int] | None = None) -> Book:
    """Attach map data to steps and build the Book. Per process n, Step.norms is the union of
    the norm keys of the boxes covering the step (n in box.covers), Step.basis is those boxes'
    ref values that are basis markers, Step.boxes their ids. Book.norms holds the union of the
    per-process merged norms (spec-local NORMS included) with every citing step recorded."""
    book = Book(processes=processes, norms={}, cases=list(cases), listed=set(listed), demo_sha=sha,
                strict=None if strict is None else set(strict))
    for n, proc in sorted(processes.items()):
        m = maps[n]
        merged = _merged_norms(norms, m.norms)
        for key, norm in merged.items():
            # fresh copies: citing steps accumulate on the Book's norms, never the caller's
            book.norms.setdefault(key, Norm(key=norm.key, title=norm.title,
                                            meaning=norm.meaning, url=norm.url))
        by_num = {s.n: s for s in proc.steps}
        for box in m.boxes:
            for s in sorted(box.covers):
                step = by_num.get(s)
                if step is None:
                    continue                        # not a step of this process: check() reports it
                if box.id not in step.boxes:
                    step.boxes.append(box.id)
                own = step.scheme_norms if getattr(box, 'link', None) else step.norms
                for key in box.norms:
                    if key not in own:
                        own.append(key)
                if box.ref in basis_markers() and box.ref not in step.basis:
                    step.basis.append(box.ref)
        for step in proc.steps:
            for key in step.norms + [k for k in step.scheme_norms if k not in step.norms]:
                norm = book.norms.get(key)
                if norm is not None and (n, step.n) not in norm.steps:
                    norm.steps.append((n, step.n))
    for norm in book.norms.values():
        norm.steps.sort()
    return book


def covered_by(cases: list[Case], process: int, n: int) -> list[Case]:
    """The cases covering step n of process — @wip cases excluded: a step whose only case is
    wip counts as uncovered, never as «not built yet» coverage."""
    return [c for c in cases if (process, n) in c.steps and not c.wip]


def _clip(text: str, limit: int = 60) -> str:
    return text if len(text) <= limit else text[:limit] + '…'


def check(book: Book, maps: dict[int, 'MapSpec'], norms: dict[str, Norm]) -> Book:
    """Verify every reference; append to book.errors (book.errors/warnings). A step of a listed
    process with neither a norm nor a basis marker is «P3:18: no basis» (model.msg.no_basis) — an error; the same
    finding on an unlisted process is a warning. maps and the shared norms are needed to resolve
    box steps and norm keys per process."""
    for n, proc in sorted(book.processes.items()):
        m = maps[n]
        count = len(proc.steps)
        nums = {s.n for s in proc.steps}
        for k, text in proc.lead_notes:
            # lead notes pass through untouched; len(steps) + 1 is the trailing note
            if not 1 <= k <= count + 1:
                book.errors.append(
                    t('model.msg.lead_note_step', n=n, text=_clip(text), k=k, last=count + 1))
        merged = _merged_norms(norms, m.norms)
        for box in m.boxes:
            for s in sorted(box.covers):
                if s == 0:
                    continue   # «0a»: the context box before step 1 — pinned by Task 3, not a step
                if s not in nums:
                    book.errors.append(t('model.msg.box_step', n=n, box=box.id, s=s, count=count))
            for key in box.norms:
                if key not in merged:
                    book.errors.append(t('model.msg.box_norm', n=n, box=box.id, key=key))
        covering: dict[int, list] = {}
        for box in m.boxes:
            for s in box.covers:
                if s in nums:
                    covering.setdefault(s, []).append(box)
        for step in proc.steps:
            # a basis is a cited norm or one of the four basis markers; a free-text ref is not one (stop-and-fix, 09.11)
            if not step.norms and not step.basis and not step.scheme_norms:
                msg = t('model.msg.no_basis', n=n, k=step.n)
                (book.errors if n in book.strict else book.warnings).append(msg)
    for case in book.cases:
        for p, s in case.steps:
            if p not in book.processes or s not in {st.n for st in book.processes[p].steps}:
                book.errors.append(
                    t('model.msg.case_step', file=case.file, title=case.title, p=p, s=s))
        for tag in unreadable_step_tags(case.tags):
            w = t('model.msg.step_tag', file=case.file, tag=tag)
            if w not in book.warnings:
                book.warnings.append(w)
    return book


# Figures, tables and schemes under a diagram (the content project's readers fill them)
@dataclass
class Figure:
    alt: str
    src: Path    # the source file shown
    name: str    # its published name, unique across the book
    note: str | None = None   # the plain paragraph right under the image in the source (e.g. a colour legend)


@dataclass
class Table:
    """A Markdown table under a bold lead inside a diagram section (e.g. «What can happen in the window…»)."""
    title: str
    lead: str
    header: list[str]
    rows: list[list[str]] = field(default_factory=list)


@dataclass
class FigureBlock:
    title: str
    lead: str
    figures: list[Figure] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)


@dataclass
class Scheme:
    letter: str
    slug: str
    title: str
    lead: str
    figures: list[Figure] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    map_index: int | None = None                           # which figure is the clickable map
    refs: dict[str, list[str]] = field(default_factory=dict)   # node id -> keys, in file order
    labels: dict[str, str] = field(default_factory=dict)        # node id -> label text
    notes: str = ''                                         # the section's plain text, for the norm check


def step_tag() -> re.Pattern:
    """Step tags: @P<n>:<k>, or a range @P<n>:<a>–<b> (en dash) / @P<n>:<a>-<b> (hyphen); P is notation.process."""
    return compiled('step_tag', lambda: re.compile(rf"@{re.escape(t('notation.process'))}(\d+):(\d+)(?:[–-](\d+))?"))


def unreadable_step_tags(tags: list[str]) -> list[str]:
    """Step tags the reader could not read: a non-numeric step (@P4:note) or a reversed range
    (@P2:5–2). step_tag() matches neither, so without this they would drop silently."""
    bad: list[str] = []
    for tag in tags:
        m = step_tag().fullmatch(tag)
        if m:
            if m.group(3) is not None and int(m.group(3)) < int(m.group(2)):
                bad.append(tag)
        elif re.match(rf"^@{re.escape(t('notation.process'))}\d+:", tag):
            bad.append(tag)
    return bad
