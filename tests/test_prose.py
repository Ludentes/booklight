from bookengine.model import Book, Norm, Process, Step
from bookengine.prose import check_prose, parse_prose


def _book(listed=frozenset({3})):
    steps = [Step(process=3, n=i, frm='K', to='BE', text=f's{i}', notes=[], marks={'target'},
                  norms=(['a'] if i == 2 else []), basis=([] if i == 2 else ['action']), boxes=[]) for i in (1, 2, 3, 4)]
    norms = {'a': Norm('a', 'Rule 3 of Code 7', '', '', []), 'b': Norm('b', 'Rule 6 of Code 9', '', '', []),
             'g': Norm('g', 'Code 7', '', '', [])}
    return Book(processes={3: Process(n=3, title='t', actors={}, steps=steps)}, norms=norms, cases=[],
                listed=set(listed), demo_sha='x', errors=[], warnings=[])


def _text(**blocks):
    return '\n'.join(f'## P3:{n}\n{b}\n' for n, b in sorted((int(k[1:]), v) for k, v in blocks.items()))


def test_missing_text_error():
    book = _book()
    check_prose(book, {3: parse_prose(_text(s1='x', s2='(Rule 3 of Code 7)', s3='x'), 3)})
    assert 'P3:4: no text' in book.errors


def test_missing_text_only_warns_when_unlisted():
    book = _book(listed=set())
    check_prose(book, {})
    assert not book.errors and any('no text' in w for w in book.warnings)


def test_unknown_heading_error():
    book = _book()
    check_prose(book, {3: parse_prose(_text(s1='x', s2='(Rule 3 of Code 7)', s3='x', s4='x', s9='x'), 3)})
    assert any('P3:9' in e and 'no such step' in e for e in book.errors)


def test_foreign_norm_error():
    book = _book()
    check_prose(book, {3: parse_prose(_text(s1='x', s2='(Rule 3 of Code 7)', s3='x', s4='see (Rule 6 of Code 9)'), 3)})
    assert any(e.startswith('P3:4') and 'Rule 6 of Code 9' in e for e in book.errors)


def test_cites_step_norm_ok():
    # a neighbour's norm is allowed; the generic «Code 7» inside the specific title is not a separate citation
    book = _book()
    check_prose(book, {3: parse_prose(_text(s1='(Rule 3 of Code 7)', s2='by (Rule 3 of Code 7)', s3='x', s4='x'), 3)})
    assert book.errors == []


def test_step_with_norms_must_cite_one():
    book = _book()
    check_prose(book, {3: parse_prose(_text(s1='x', s2='no citation', s3='x', s4='x'), 3)})
    assert any(e.startswith('P3:2') and 'cites none' in e for e in book.errors)
