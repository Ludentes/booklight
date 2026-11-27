"""Task 9. prose/dN.md → the text of each step; prose/intro/dN.md → the process introduction.

Format of prose/dN.md: a `## P{n}:{k}` heading (notation.process) per step, then 1–3 paragraphs. check_prose(book, texts) adds:
- an error (a warning for an unlisted process) for a step with no text;
- an error for a heading naming a step the source doesn't have;
- an error for a norm cited in a step's text that is neither that step's norm nor a neighbour's (k−1, k+1);
- an error for a step with norms whose text cites none of them.
A norm is cited when its norms_lib `title` appears in the text. Titles are matched longest first and each match is
consumed, so a generic act name inside a fuller citation of an article of it is not a second citation.
"""
from __future__ import annotations

import re

from bookengine.config import site
from bookengine.model import Book, ref_label, step_label
from bookengine.texts import compiled, t, words


def _head() -> re.Pattern:
    """A step heading in prose/d<n>.md: «## P3:18», P being notation.process."""
    return compiled('prose_head', lambda: re.compile(rf"^## {re.escape(t('notation.process'))}(\d+):(\d+)[ \t]*$", re.M))


def parse_prose(text: str, n: int) -> dict[int, str]:
    """Step number -> its text (stripped). A heading of another process is kept under a negative key so the check sees it."""
    out: dict[int, str] = {}
    heads = list(_head().finditer(text))
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        p, k = int(h.group(1)), int(h.group(2))
        out[k if p == n else -k] = text[h.end():end].strip()
    return out


def load_prose(n: int) -> dict[int, str]:
    f = site().prose / f'd{n}.md'
    return parse_prose(f.read_text(encoding='utf-8'), n) if f.exists() else {}


def load_intro(n: int) -> str | None:
    f = site().prose / 'intro' / f'd{n}.md'
    return f.read_text(encoding='utf-8').strip() if f.exists() else None


def cited_norms(text: str, titles: dict[str, str]) -> set[str]:
    cited, rest = set(), text
    for key, title in sorted(titles.items(), key=lambda kv: -len(kv[1])):
        if title and title in rest:
            cited.add(key)
            rest = rest.replace(title, '\x00')
    return cited


def check_prose(book: Book, texts: dict[int, dict[int, str]]) -> None:
    titles = {k: v.title for k, v in book.norms.items()}
    for n, proc in sorted(book.processes.items()):
        steps = {s.n: s for s in proc.steps}
        blocks = texts.get(n, {})
        for k in sorted(blocks):
            if k not in steps:
                book.errors.append(t('prose.msg.heading_no_step', n=n, p=n if k > 0 else '?', k=abs(k)))
        for k, s in steps.items():
            body = blocks.get(k, '')
            if not body:
                (book.errors if n in book.strict else book.warnings).append(t('prose.msg.no_text', where=step_label(n, k)))
                continue
            near = {key for m in (k - 1, k, k + 1) if m in steps for key in steps[m].norms + steps[m].scheme_norms}
            cited = cited_norms(body, titles)
            for key in sorted(cited - near):
                book.errors.append(t('prose.msg.cites_other', n=n, k=k, title=titles[key]))
            if s.norms and not (cited & set(s.norms)):
                book.errors.append(t('prose.msg.cites_none', n=n, k=k, norms=', '.join(titles.get(x, x) for x in s.norms)))


# --- scheme pages (design 2026-11-13): prose/scheme-<letter>.md (Site.scheme_prose) keyed «## I:F-A2» ---
def _scheme_head(letter: str) -> re.Pattern:
    return re.compile(rf'^## {re.escape(letter)}:(\S+)[ \t]*$', re.M)


def parse_scheme_prose(text: str, letter: str) -> dict[str, str]:
    heads = list(_scheme_head(letter).finditer(text))
    return {h.group(1): text[h.end():(heads[i + 1].start() if i + 1 < len(heads) else len(text))].strip()
            for i, h in enumerate(heads)}


def scheme_prose_file(letter: str) -> str:
    """The scheme's prose file name: Site.scheme_prose, or scheme-<letter>.md."""
    return site().scheme_prose.get(letter, f'scheme-{letter.lower()}.md')


# a section with no norm must name its basis: one of the words in notation.scheme_basis, matched in lower case


def load_scheme_prose(letter: str) -> dict[str, str]:
    f = site().prose / scheme_prose_file(letter)
    return parse_scheme_prose(f.read_text(encoding='utf-8'), letter) if f.exists() else {}


def _check_refs(book: Book, src: str, letter: str, what: str, refs: dict[str, list[str]], labels: dict[str, str],
                notes: str, blocks: dict[str, str]) -> None:
    """One drawing's commentary: unknown key — error; no text — warning; no basis or a norm the source doesn't cite
    for this element (its node label or `notes`) — error."""
    titles = {k: v.title for k, v in book.norms.items()}
    node_of = {k: node for node, keys in refs.items() for k in keys}
    for key in blocks:
        if key not in node_of:
            book.errors.append(t('prose.msg.heading_no_element', src=src, label=ref_label(letter, key), what=what))
    for key, node in node_of.items():
        body = blocks.get(key, '')
        if not body:
            msg = t('prose.msg.no_text', where=ref_label(letter, key))
            book.warnings.append(msg)
            book.element_no_text.append(msg)
            continue
        allowed = cited_norms(labels.get(node, '') + '\n' + notes, titles)
        cited = cited_norms(body, titles)
        if not (cited & allowed) and not any(m in body.lower() for m in words('notation.scheme_basis')):
            book.errors.append(t('prose.msg.element_no_basis', label=ref_label(letter, key)))
        for k in sorted(cited - allowed):
            book.errors.append(t('prose.msg.element_cites_other', label=ref_label(letter, key), title=titles[k]))


# --- process figures (plan Task 8b): prose/d<n>-fig.md keyed «## r1:free», one file per diagram ---
FIG_PROSE = {9: 'd9-fig.md', 10: 'd10-fig.md'}
_FIG_HEAD = re.compile(r'^## ([a-z][a-z0-9]*):(\S+)[ \t]*$', re.M)


def parse_figure_prose(text: str) -> dict[str, dict[str, str]]:
    heads = list(_FIG_HEAD.finditer(text))
    out: dict[str, dict[str, str]] = {}
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        out.setdefault(h.group(1), {})[h.group(2)] = text[h.end():end].strip()
    return out


def load_figure_prose(n: int) -> dict[str, dict[str, str]]:
    f = site().prose / FIG_PROSE.get(n, f'd{n}-fig.md')
    return parse_figure_prose(f.read_text(encoding='utf-8')) if f.exists() else {}


def check_figure_prose(book: Book, figs: dict[int, dict[str, tuple]], texts: dict[int, dict[str, dict[str, str]]],
                       section_texts: dict[int, str]) -> None:
    """figs: n -> figure letter -> (refs, labels). The norms allowed are those the process's diagram section cites."""
    for n, by_letter in figs.items():
        src = f'prose/{FIG_PROSE.get(n, f"d{n}-fig.md")}'
        for letter in texts.get(n, {}):
            if letter not in by_letter:
                book.errors.append(t('prose.msg.no_figure', src=src, letter=letter, n=n))
        for letter, (refs, labels) in by_letter.items():
            _check_refs(book, src, letter, t('prose.what_figure', letter=letter), refs, labels, section_texts.get(n, ''),
                        texts.get(n, {}).get(letter, {}))


def check_scheme_prose(book: Book, schemes: dict, texts: dict[str, dict[str, str]]) -> None:
    """Unknown key: error. A referenced element without text: warning (the page shows scheme.text_pending). A cited norm
    the source doesn't cite for that element — in its node label or in the scheme section's notes — error."""
    for letter, s in schemes.items():
        _check_refs(book, f'prose/{scheme_prose_file(letter)}', letter, t('prose.what_scheme', letter=letter), s.refs, s.labels,
                    s.notes, texts.get(letter, {}))


def strict_text(book: Book) -> None:
    """The deploy gate (--strict-text, plan Task 9): every scheme or figure element without text becomes an error. A step
    without text stays what check_prose made it (an error on a listed process, a warning on a draft or unlisted one)."""
    book.errors += [f'{w} (--strict-text)' for w in book.element_no_text]
