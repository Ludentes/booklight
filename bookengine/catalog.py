"""prose/processes.tsv: how the book names and groups the processes for the client — n, group, title, one-line summary.
The source keeps its own headings and the diagrams are untouched; only the book's titles, sidebar and map use these."""
from __future__ import annotations

from pathlib import Path

from bookengine.config import site
from bookengine.model import Book
from bookengine.texts import t

Row = tuple[int, str, str, str]


def load_catalog(path: Path | None = None) -> list[Row]:
    path = path or site().prose / 'processes.tsv'
    rows: list[Row] = []
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        n, group, title, summary = line.split('\t')
        rows.append((int(n), group.strip(), title.strip(), summary.strip()))
    return rows


def apply_catalog(book: Book, rows: list[Row]) -> None:
    named = {r[0] for r in rows}
    for n in sorted(book.listed - named):
        book.errors.append(t('catalog.msg.no_row', n=n))
    for n, _, title, _ in rows:
        if n in book.processes:
            book.processes[n].title = title
    book.catalog = [r for r in rows if r[0] in book.listed]
