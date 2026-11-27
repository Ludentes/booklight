"""i18n Task 4b: the writers' page texts come from the catalogue (marked catalogue: every key visible as ⟦key⟧)."""
import re
from dataclasses import replace

import pytest

from bookengine import config
from bookengine.model import Book, Case, Norm, Process, Step
from conftest import marked_catalogue

CYRILLIC = re.compile('[\u0400-\u04ff]')


@pytest.fixture
def marked(tmp_path):
    original = config.site()
    config.configure(replace(original, texts=marked_catalogue(tmp_path), content=tmp_path / 'content',
                             data=tmp_path / 'data', prose=tmp_path / 'prose'))
    yield tmp_path
    config.configure(original)


def _book():
    steps = [Step(process=3, n=k, frm='K', to='BE', text='s', notes=[], marks={'target'}, norms=['a'], basis=[],
                  boxes=[]) for k in (1, 2)]
    case = Case(file='acceptance/cases/x.feature', title='Case one', tags=['@P3:1'], steps=[(3, 1)], text='Given x', screens=[])
    return Book(processes={3: Process(n=3, title='Three', actors={}, steps=steps)},
                norms={'a': Norm('a', 'Rule 1', 'meaning', 'https://example.org', [(3, 1)])},
                cases=[case], listed={3}, demo_sha='abc', errors=[], warnings=['w1'])


def test_writer_pages_from_catalogue(marked):
    from bookengine.write.coverage import write_cases, write_coverage
    from bookengine.write.glossary import write_glossary
    from bookengine.write.norm_pages import write_norm_pages
    from bookengine.write.overview import write_overview
    book = _book()
    (marked / 'prose').mkdir()
    write_cases(book)
    write_coverage(book)
    write_norm_pages(book)
    write_overview(book)
    write_glossary(book, [('Term', 'Definition')])
    pages = {p.relative_to(marked / 'content').as_posix(): p.read_text(encoding='utf-8')
             for p in (marked / 'content').rglob('*.md')}
    text = '\n'.join(pages.values())
    for key in ('coverage.title', 'coverage.lead', 'coverage.uncovered', 'coverage.not_verified', 'coverage.warnings',
                'coverage.tests_title', 'coverage.cases_file', 'coverage.steps', 'norm_pages.title',
                'norm_pages.official', 'norm_pages.citing_steps', 'overview.title', 'overview.lead',
                'overview.disclaimer', 'glossary.title'):
        assert f'⟦{key}⟧' in text, key
    assert not CYRILLIC.search(text)
