"""Task 10. Overview (routes.overview): prose/overview.md verbatim when present; otherwise a short
generated page — the listed processes, the hand-offs between processes (P<m>:<k> references plus
prose/handoffs.tsv rows), and the disclaimer about our reading of the acts, stated once.

Task 12 will extend this page with the participants and the hand-off map.
"""
from __future__ import annotations

from pathlib import Path

from bookengine.config import route, site
from bookengine.model import Book, step_id
from bookengine.texts import t
from bookengine.write import Written, with_base_md
from bookengine.xref import load_handoffs, process_links


def write_overview(book: Book, written: Written | None = None,
                   handoffs_path: Path | None = None) -> Written:
    written = written or Written()
    prose_overview = site().prose / 'overview.md'
    if prose_overview.exists():
        text = prose_overview.read_text(encoding='utf-8')
        if not text.lstrip().startswith('---'):
            text = f"---\ntitle: {t('overview.title')}\n---\n\n" + text
    else:
        text = f"---\ntitle: {t('overview.title')}\ndescription: {t('overview.description')}\n---\n\n"
        text += t('overview.lead') + '\n\n'
        for n in sorted(book.listed):
            proc = book.processes[n]
            text += f'- [{_name(book, n)}]({route("processes")}{n}/)\n'
            written.href(f'{route("processes")}{n}/')
        text += f"\n## {t('overview.handoffs')}\n\n" + t('overview.handoffs_lead') + '\n\n'
        rows = _handoff_rows(book, handoffs_path, written)
        if rows:
            text += f"| {t('overview.col_from')} | {t('overview.col_to')} | {t('overview.col_where')} |\n|---|---|---|\n"
            for frm, to, where in rows:
                text += f'| {frm} | {to} | {where} |\n'
        else:
            text += t('overview.handoffs_none') + '\n'
        text += f"\n{t('overview.disclaimer')}\n"
    (site().content / f'{site().routes.overview}.md').write_text(with_base_md(text), encoding='utf-8')
    written.page(route('overview'))
    written.href(route('overview'))
    return written


def _name(book: Book, n: int) -> str:
    p = t('notation.process')
    return f'{p}{n}. {book.processes[n].title}' if n in book.processes else f'{p}{n}'


def _handoff_rows(book: Book, handoffs_path: Path | None, written: Written) -> list[tuple[str, str, str]]:
    """One row per (from process, to process): the steps that say it, as links; handoffs.tsv rows add their reason."""
    import re
    pairs: dict[tuple[int, int], list[str]] = {}
    for n in sorted(book.listed):
        for l in process_links(book, handoffs_path)[n]['out']:
            q = int(re.match(rf"{re.escape(t('notation.process'))}(\d+)", l['to']).group(1))
            k = int(l['from'].split('-')[1])
            cell = f"[{t('overview.step', k=k)}]({route('processes')}{n}/#{step_id(n, k)})"
            written.href(f'{route("processes")}{n}/#{step_id(n, k)}')
            pairs.setdefault((n, q), [])
            if cell not in pairs[(n, q)]:
                pairs[(n, q)].append(cell)
    for p1, k1, p2, k2, why in load_handoffs(book, handoffs_path):
        if p1 in book.listed:
            plain = f"[{t('overview.step', k=k1)}]({route('processes')}{p1}/#{step_id(p1, k1)})"
            cell = plain + (f' — {why}' if why else '')
            written.href(f'{route("processes")}{p1}/#{step_id(p1, k1)}')
            cells = pairs.setdefault((p1, p2), [])
            if plain in cells:   # the step's arrow already names the other process: one link, with the reason
                cells[cells.index(plain)] = cell
            elif cell not in cells:
                cells.append(cell)
    def step_no(cell: str) -> int:
        return int(cell.split(']')[0].split()[-1])
    return [(_name(book, a), _name(book, b), ', '.join(sorted(cells, key=step_no))) for (a, b), cells in sorted(pairs.items())]
