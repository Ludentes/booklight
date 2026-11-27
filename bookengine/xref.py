"""P<m>:<k> cross-references (notation.process) between processes.

ref_re() builds the reference regex from the catalogue's notation; a content project with its own reference checker
can assert that, with its notation, the regex source is identical to its checker's (the docs book does). On top of that: prose/handoffs.tsv (from step, to step, why) and
the per-process links_in/links_out blocks of the process JSON.
"""
from __future__ import annotations

import re
from pathlib import Path

from bookengine.config import route, site
from bookengine.model import Book, step_id, step_label
from bookengine.texts import compiled, t


def _p() -> str:
    return re.escape(t('notation.process'))


def ref_re() -> re.Pattern:
    """A step reference «P3:18», or a range «P3:18–20» (en dash or hyphen); P is notation.process."""
    return compiled('xref_ref', lambda: re.compile(rf'{_p()}(\d+):(\d+)(?:[–-](\d+))?'))


def _handoff_step() -> re.Pattern:
    return compiled('xref_handoff', lambda: re.compile(rf'^{_p()}(\d+):(\d+)$'))


def refs(s: str) -> set[tuple[int, int]]:
    out = set()
    for n, a, b in ref_re().findall(s):
        for k in range(int(a), int(b or a) + 1):
            out.add((int(n), k))
    return out


def load_handoffs(book: Book, path: Path | None = None) -> list[tuple[int, int, int, int, str]]:
    """prose/handoffs.tsv rows as (from_process, from_step, to_process, to_step, why), when the
    file exists. A malformed row or a step that doesn't exist in the source is an error — never a drop."""
    path = path or (site().prose / 'handoffs.tsv')
    cache: dict = book.__dict__.setdefault('_handoffs_cache', {})
    if path in cache:
        return cache[path]
    if not path.exists():
        cache[path] = []
        return []
    rows: list[tuple[int, int, int, int, str]] = []
    for i, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        cols = line.split('\t')
        if len(cols) != 3:
            book.errors.append(t('xref.msg.handoff_columns', i=i, cols=len(cols)))
            continue
        a, b, why = (c.strip() for c in cols)
        ma, mb = _handoff_step().match(a), _handoff_step().match(b)
        if not ma or not mb:
            book.errors.append(t('xref.msg.handoff_form', i=i, a=a, b=b))
            continue
        p1, k1, p2, k2 = int(ma[1]), int(ma[2]), int(mb[1]), int(mb[2])
        bad = False
        step_count = {n: len(p.steps) for n, p in book.processes.items()}
        for p, k, word, label in ((p1, k1, t('xref.from'), a), (p2, k2, t('xref.to'), b)):
            if p not in step_count:
                book.errors.append(t('xref.msg.handoff_no_process', i=i, word=word, label=label, p=p))
                bad = True
            elif not 1 <= k <= step_count[p]:
                book.errors.append(t('xref.msg.handoff_no_step', i=i, word=word, label=label, p=p, count=step_count[p]))
                bad = True
        if bad:
            continue
        rows.append((p1, k1, p2, k2, why))
    cache[path] = rows
    return rows


def _window_lead() -> re.Pattern:
    """A lead note that opens a window: «Window 2» (notation.window_lead)."""
    return compiled('xref_window_lead', lambda: re.compile(rf"{re.escape(t('notation.window_lead'))} (\d+)\b"))


def _window_ref() -> re.Pattern:
    """A reference to another process's window: «P9, window 2» (notation.window_ref)."""
    return compiled('xref_window_ref',
                    lambda: re.compile(rf"{_p()}(\d+),?\s*{re.escape(t('notation.window_ref'))}\s*(\d+)"))


def _proc_ref() -> re.Pattern:
    return compiled('xref_proc_ref', lambda: re.compile(rf'{_p()}(\d+)(?![:\d])'))


def _href(book: Book, p: int, k: int) -> str | None:
    """Link to a step — None when the process is unlisted (the page doesn't exist yet, so the
    label is written as plain text without href: no dead links)."""
    return f'{route("processes")}{p}/#{step_id(p, k)}' if p in book.listed else None


def process_links(book: Book, handoffs_path: Path | None = None) -> dict[int, dict[str, list[dict]]]:
    """links_in/links_out per listed process, from the P<m>:<k> references in each step's source text
    and notes, plus the rows of prose/handoffs.tsv. Self-process references are links only when a
    hand-offs row names them; plain in-text references to one's own steps stay out."""
    links: dict[int, dict[str, list[dict]]] = {n: {'in': [], 'out': []} for n in book.listed}
    seen: set[tuple[str, int, str, int]] = set()

    def add(kind: str, p: int, entry: dict, other: int) -> None:
        key = (kind, p, entry.get('from', ''), entry.get('to') or '', other)
        if key in seen:
            return
        seen.add(key)
        links[p][kind].append(entry)

    # «Window N» lead notes (notation.window_lead) mark where each window starts: «P9, window N» elsewhere links to that step (09.11)
    windows = {(n, int(w.group(1))): k for n, pr in book.processes.items() for k, note in pr.lead_notes
               if (w := _window_lead().match(note))}
    for q, proc in sorted(book.processes.items()):
        for s in proc.steps:
            texts = [s.text, *s.notes]
            found = set().union(*(refs(x) for x in texts))
            for x in texts:
                for m in _window_ref().finditer(x):
                    if (int(m.group(1)), int(m.group(2))) in windows:
                        found.add((int(m.group(1)), windows[(int(m.group(1)), int(m.group(2)))]))
            # a mention of another process with no step («as in P1», «→ P10») links to its page
            whole = {int(v) for x in texts for v in _proc_ref().findall(x)} - {q} - {p for p, _ in found}
            for p in sorted(whole):
                if p not in book.processes:
                    continue
                if q in links:
                    add('out', q, {'from': step_id(q, s.n), 'to': f"{t('notation.process')}{p}",
                                   'href': f'{route("processes")}{p}/' if p in book.listed else None}, 0)
                if p in links:
                    add('in', p, {'from': step_label(q, s.n), 'href': _href(book, q, s.n), 'to': None}, s.n)
            for p, k in sorted(found):
                if p == q:
                    continue            # an in-text reference to one's own process is not a link
                if q in links:
                    add('out', q, {'from': step_id(q, s.n), 'to': step_label(p, k),
                                   'href': _href(book, p, k)}, k)
                if p in links:
                    add('in', p, {'from': step_label(q, s.n), 'href': _href(book, q, s.n),
                                  'to': step_id(p, k)}, s.n)
    for p1, k1, p2, k2, _why in load_handoffs(book, handoffs_path):
        if p1 in links:
            add('out', p1, {'from': step_id(p1, k1), 'to': step_label(p2, k2),
                            'href': _href(book, p2, k2)}, k2)
        if p2 in links:
            add('in', p2, {'from': step_label(p1, k1), 'href': _href(book, p1, k1),
                           'to': step_id(p2, k2)}, k1)
    for n in links:
        links[n]['in'].sort(key=lambda e: (e['from'], e['to'] or ''))
        links[n]['out'].sort(key=lambda e: (e['from'], e['to']))
    return links


# --- diagram pages (design 2026-11-13): references in prose become links ---
def _scheme_ref() -> re.Pattern:
    """«<letter>:<key>» for the letters in Site.scheme_slugs; a key is letters and digits joined by hyphens."""
    def build():
        letters = ''.join(sorted(site().scheme_slugs))
        if not letters:
            return re.compile(r'(?!)')
        return re.compile(rf'(?<![^\W_])([{re.escape(letters)}]):([^\W_]+(?:-[^\W_]+)*)')
    return compiled('xref_scheme_ref', build)


def link_refs(text: str, listed: set[int], steps: dict[int, int], schemes: dict[str, set[str]],
              errors: list[str], where: str, hrefs: list[str]) -> str:
    """Prose as escaped HTML with «P<n>:<k>» linked (listed process, existing step; a range links its first step) and
    «<letter>:<key>» linked to the scheme page. An unknown scheme key is an error naming `where`; a step of an
    unlisted process stays plain text (no dead links). Every href made is appended to `hrefs` for check_links."""
    from html import escape
    from bookengine.model import ref_anchor
    out, pos = [], 0
    matches = sorted([(m.start(), m.end(), 'step', m) for m in ref_re().finditer(text)]
                     + [(m.start(), m.end(), 's', m) for m in _scheme_ref().finditer(text)]
                     + [(m.start(), m.end(), r, m) for r in site().link_rules for m in r.pattern.finditer(text)],
                     key=lambda x: x[0])
    for start, end, kind, m in matches:
        if start < pos:
            continue
        href = None
        if not isinstance(kind, str):   # a content project's LinkRule
            href = kind.href(m, errors, where)
        elif kind == 'step':
            n, k = int(m.group(1)), int(m.group(2))
            if n in listed and 1 <= k <= steps.get(n, 0):
                href = f'{route("processes")}{n}/#{step_id(n, k)}'
        else:
            letter, key = m.group(1), m.group(2)
            if key in schemes.get(letter, set()):
                href = f'{route("schemes")}{site().scheme_slugs[letter]}/#{ref_anchor(letter, key)}'
            else:
                errors.append(t('xref.msg.no_element', where=where, ref=m.group(0), letter=letter))
        out.append(escape(text[pos:start], quote=False))
        label = escape(m.group(0), quote=False)
        if href:
            hrefs.append(href)
            out.append(f'<a href="{site().base}{href}">{label}</a>')
        else:
            out.append(label)
        pos = end
    out.append(escape(text[pos:], quote=False))
    return ''.join(out)


def apply_link_rules_html(html: str, errors: list[str], where: str, hrefs: list[str]) -> str:
    """Site.link_rules applied to already-escaped HTML (figure notes, table cells): each rule's pattern is linked to the
    page its href returns, in the text outside tags and outside existing links only. link_refs does the same for plain
    prose. The rules are the content project's (docs links «document 50, …» to that document's page); the engine
    knows no pattern of its own."""
    def one(rule):
        def sub(m: re.Match) -> str:
            href = rule.href(m, errors, where)
            hrefs.append(href)
            return f'<a href="{site().base}{href}">{m.group(0)}</a>'
        return sub
    parts = re.split(r'(<[^>]+>)', html)
    inside_a = False
    for i, part in enumerate(parts):
        if part.startswith('<'):
            inside_a = part.startswith('<a ') or (inside_a and not part.startswith('</a'))
        elif not inside_a:
            for rule in site().link_rules:
                part = rule.pattern.sub(one(rule), part)
            parts[i] = part
    return ''.join(parts)
