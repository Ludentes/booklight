"""i18n Task 4a: model, prose and xref take their messages and notation from the catalogue."""
import re
from dataclasses import replace

import pytest

from bookengine import config
from bookengine.model import Book, Norm, Process, Step
from conftest import marked_catalogue

OLD = re.compile('[\u0400-\u04ff]|no text|no basis|there is no such')


@pytest.fixture
def marked(tmp_path):
    original = config.site()
    config.configure(replace(original, texts=marked_catalogue(tmp_path)))
    yield
    config.configure(original)   # configure() also drops the cached catalogue


def _book():
    steps = [Step(process=3, n=1, frm='K', to='BE', text='s', notes=[], marks={'target'}, norms=[], basis=[], boxes=[])]
    return Book(processes={3: Process(n=3, title='t', actors={}, steps=steps)},
                norms={'a': Norm('a', 'Rule 1', '', '', [])}, cases=[], listed={3}, demo_sha='x', errors=[], warnings=[])


def test_prose_messages_from_catalogue(marked):
    from bookengine.prose import check_prose, parse_prose
    book = _book()
    check_prose(book, {3: parse_prose('## ⟦notation.process⟧3:9\nx\n', 3)})
    assert book.errors == ['⟦prose.msg.heading_no_step⟧', '⟦prose.msg.no_text⟧']
    assert not any(OLD.search(e) for e in book.errors)


def test_xref_notation_from_catalogue(marked):
    from bookengine.xref import link_refs, refs
    assert refs('⟦notation.process⟧3:1–2 and P3:4') == {(3, 1), (3, 2)}
    errors, hrefs = [], []
    html = link_refs('⟦notation.process⟧3:1, I:nope', {3}, {3: 1}, {'I': set()}, errors, 'w', hrefs)
    assert hrefs == ['/processes/3/#⟦notation.anchor⟧3-1'] and errors == ['⟦xref.msg.no_element⟧']
    assert 'href=' in html


def test_model_step_tag_and_labels(marked):
    from bookengine.model import step_id, step_label, step_tag, unreadable_step_tags
    assert step_id(3, 1) == '⟦notation.anchor⟧3-1' and step_label(3, 1) == '⟦notation.process⟧3:1'
    assert step_tag().fullmatch('@⟦notation.process⟧3:1-4') and not step_tag().fullmatch('@P3:1')
    assert unreadable_step_tags(['@⟦notation.process⟧3:note']) == ['@⟦notation.process⟧3:note']
