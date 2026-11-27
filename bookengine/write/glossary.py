"""Task 10. Glossary: GLOSSARY.md and ABBREVIATIONS.md as one Starlight page, rendered as they
are — term as a heading, the source's definition (http links kept) as its body."""
from __future__ import annotations

from bookengine.config import route, site
from bookengine.model import Book
from bookengine.texts import t
from bookengine.write import Written, with_base_md


def write_glossary(book: Book, entries: list[tuple[str, str]], written: Written | None = None) -> Written:
    written = written or Written()
    body = f"---\ntitle: {t('glossary.title')}\ndescription: {t('glossary.description')}\n---\n\n"
    for term, definition in entries:
        body += f'### {term}\n\n{definition}\n\n'
    (site().content / f'{site().routes.glossary}.md').write_text(with_base_md(body), encoding='utf-8')
    written.page(route('glossary'))
    written.href(route('glossary'))
    return written
