"""The borscht sample's readers: the model joins and checks clean, uses every mark and both norm families, and its
negative controls fail with the engine's own messages (borscht plan, Task 3)."""
import pytest

from bookengine.texts import t
from bookengine.write.norm_pages import act_of
from sample_helpers import edit, sample, sample_copy  # noqa: F401 (fixtures)
from sample.gen.build import load_book
from sample.gen.seq import parse_processes


def test_book_has_no_errors(sample):
    book, _ = load_book()
    assert book.errors == []


def test_expected_warnings(sample):
    book, _ = load_book()
    expected = {t('prose.msg.no_text', where='P5:1'), t('prose.msg.no_text', where='P5:2'),   # P5: unlisted, so warnings
                t('model.msg.step_tag', file='cases/broth.feature', tag='@P2:note'),
                t('prose.msg.no_text', where='P4:3')}
    assert set(book.warnings) == expected, sorted(book.warnings)


def test_every_mark_used(sample):
    book, _ = load_book()
    used = set().union(*(s.marks for p in book.processes.values() for s in p.steps))
    assert used == {'target', 'demo-differs', 'not-in-demo', '2027', 'project'}


def test_norm_families(sample):
    book, _ = load_book()
    assert {act_of(n.title) for n in book.norms.values()} == {'Kitchen Safety Code', 'House Recipe Book'}


def test_cases_cover_and_wip(sample):
    book, _ = load_book()
    assert sum(c.wip for c in book.cases) == 1
    pot = next(c for c in book.cases if 'p3-pot' in c.screens)
    assert {(3, 2), (3, 3), (3, 4)} <= set(pot.steps)


def test_bad_arrow_names_file(sample_copy):
    src = sample_copy / 'sample/sources/processes.md'
    edit(src, '    C->>M: Pays\n', '    Cook ->> : x\n')
    with pytest.raises(ValueError, match='processes.md'):
        parse_processes(src)


@pytest.mark.parametrize('where, old, new, msg', [
    ('sources/activity/d1_spec.py', "norms=['ksc-3']", "norms=['ksc-99']",
     lambda: t('model.msg.box_norm', n=1, box='5', key='ksc-99')),
    ('sources/cases/shopping.feature', '@P1:3\n', '@P1:99\n',
     lambda: t('model.msg.case_step', file='cases/shopping.feature', title='Soft beetroot is refused', p=1, s=99)),
    ('prose/d1.md', '## P1:6\n', '## P1:6\n\n## P1:99\nNothing.\n',
     lambda: t('prose.msg.heading_no_step', n=1, p=1, k=99)),
])
def test_negative_controls(sample_copy, where, old, new, msg):
    edit(sample_copy / 'sample' / where, old, new)
    book, _ = load_book()
    assert msg() in book.errors


def test_schemes(sample):
    book, extra = load_book()
    schemes = extra['schemes']
    assert set(schemes) == {'K', 'S'}
    assert schemes['K'].map_index == 0 and schemes['K'].refs == {'pantry': ['pantry'], 'stove': ['big-stove'],
                                                                  'pass': ['pass']}
    assert extra['pointers'][2][0] == 'Scheme K before process 2'
    assert book.errors == []


def test_figure_block(sample):
    _, extra = load_book()
    block = extra['figures'][3]
    assert (block.title, len(block.figures), len(block.tables)) == ('Pot sizes', 1, 1)
    assert block.figures[0].note == 'The small pot is for a trial batch.'
    assert block.tables[0].rows == [['Small', '3', '8'], ['Large', '10', '28']]


def test_link_rule_in_html(sample):
    from bookengine.xref import apply_link_rules_html
    errors: list[str] = []
    hrefs: list[str] = []
    html = apply_link_rules_html('<p>See House Recipe Book, card 2.</p>', errors, 'test', hrefs)
    assert '/norms/recipe-card-2/' in html and errors == [] and hrefs == ['/norms/recipe-card-2/']
    apply_link_rules_html('<p>House Recipe Book, card 9</p>', errors, 'test', hrefs)
    assert errors == ['test: «House Recipe Book, card 9» — no such card in the norms']


def test_scheme_element_cites_other(sample_copy):
    """A scheme element's text citing a norm its node and section don't cite is the engine's error."""
    edit(sample_copy / 'sample/prose/scheme-k.md', 'a product rule of the house.',
         'a product rule of the house; see House Recipe Book, card 3.')
    book, _ = load_book()
    assert t('prose.msg.element_cites_other', label='K:big-stove', title='House Recipe Book, card 3') in book.errors


@pytest.mark.parametrize('arrow, frm, to', [('C-xM: Pays', 'C', 'M'), ('C--xM: Pays', 'C', 'M'), ('C-)M: Pays', 'C', 'M'),
                                            ('C--)M: Pays', 'C', 'M'), ('C->M: Pays', 'C', 'M'), ('C-->M: Pays', 'C', 'M')])
def test_every_mermaid_arrow_is_a_step(sample_copy, arrow, frm, to):
    src = sample_copy / 'sample/sources/processes.md'
    edit(src, '    C->>M: Pays\n', f'    {arrow}\n')
    p1 = parse_processes(src)[1]
    assert len(p1.steps) == 6 and (p1.steps[3].frm, p1.steps[3].to, p1.steps[3].text) == (frm, to, 'Pays')


@pytest.mark.parametrize('side', ['left of C', 'right of C', 'over C'])
def test_side_notes_attach_to_the_step(sample_copy, side):
    src = sample_copy / 'sample/sources/processes.md'
    edit(src, '    C->>M: Pays\n', f'    C->>M: Pays\n    Note {side}: card only [later]\n')
    step = parse_processes(src)[1].steps[3]
    assert step.notes == ['card only [later]'] and step.marks == {'2027'}


@pytest.mark.parametrize('line', ['    C->>: Pays', '    C-x: Pays', '    ->>M: Pays'])
def test_malformed_arrow_names_file_and_line(sample_copy, line):
    src = sample_copy / 'sample/sources/processes.md'
    edit(src, '    C->>M: Pays\n', line + '\n')
    with pytest.raises(ValueError, match=r'processes\.md:\d+'):
        parse_processes(src)


def test_failed_read_writes_nothing(sample_copy):
    """A reader error stops the build before anything is cleared or written: no half book."""
    from sample.gen.build import main
    edit(sample_copy / 'sample/sources/roadmap.json', '"risk": "L",', '', )
    keep = sample_copy / 'src/data/keep.json'
    keep.parent.mkdir(parents=True)
    keep.write_text('{}')
    assert main([]) == 1
    assert keep.exists() and not (sample_copy / 'src/data/processes').exists()
