"""Routes, transliteration, scheme prose names and norm groups come from Site (i18n design 27.11, *Site gains*)."""
import re
from dataclasses import replace

import pytest

from bookengine import config
from bookengine.config import Routes, route
from bookengine.model import Book, Norm

D, I = 'P', 'I'   # the test site's process prefix and a scheme letter


@pytest.fixture(autouse=True)
def keep_site(monkeypatch):
    monkeypatch.setattr(config, '_site', config._site)


def _configure(tmp_path, **kw):
    config.configure(replace(config.site(), data=tmp_path / 'data', content=tmp_path / 'content', base='/book', **kw))


def test_route_helper(tmp_path):
    _configure(tmp_path, routes=Routes(norms='laws'))
    assert route('norms') == '/laws/' and route('norms', 'x') == '/laws/x/'
    assert route('roadmap_links') == '/roadmap/links/' and route('roadmap_milestones') == '/roadmap/milestones/'


def test_routes_in_links(tmp_path):
    _configure(tmp_path, routes=Routes(norms='laws', processes='steps', schemes='sch'))
    from bookengine.xref import link_refs
    errors, hrefs = [], []
    html = link_refs(f'{D}1:6, {I}:A1', {1}, {1: 9}, {I: {'A1'}}, errors, 'x', hrefs)
    assert errors == []
    assert all(h.startswith(('/steps/', '/sch/')) for h in hrefs) and len(hrefs) == 2
    assert 'href="/book/steps/1/' in html and 'href="/book/sch/' in html
    from bookengine.write import Written
    from bookengine.write.norm_pages import write_norm_pages
    book = Book(processes={}, norms={'n1': Norm('n1', 'Rule 1 of Code X', 'm', 'https://example.org', [])},
                cases=[], listed=set(), demo_sha='x')
    w = write_norm_pages(book, Written())
    assert '/laws/n1/' in w.pages and '/laws/' in w.pages and not any('normy' in p for p in w.pages)


def test_slugify_translit(tmp_path):
    from bookengine.write import slugify
    _configure(tmp_path, translit={'\u0434': 'd'})
    assert slugify('\u0434a b') == 'da-b'
    _configure(tmp_path, translit={})
    assert slugify('\u0434a b') == 'a-b'


def test_scheme_prose_default(tmp_path):
    from bookengine.prose import scheme_prose_file
    _configure(tmp_path)
    assert scheme_prose_file('X') == 'scheme-x.md'
    _configure(tmp_path, scheme_prose={'X': 'x-scheme.md'})
    assert scheme_prose_file('X') == 'x-scheme.md'


def test_norm_groups(tmp_path):
    from bookengine.write.norm_pages import act_of
    _configure(tmp_path)
    assert act_of('Rule 1 of Code X') == 'X'
    _configure(tmp_path, norm_groups=((re.compile(r'Code (\w+)'), 'The code {}'),))
    assert act_of('Rule 1 of Code X') == 'The code X'
