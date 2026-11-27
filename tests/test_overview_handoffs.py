"""The overview's handoffs table: a handoffs.tsv row for a step whose arrow already names the other process gives one
link carrying the reason, not two links to the same step."""
from dataclasses import replace

from bookengine import config
from bookengine.model import Book, Process, Step
from bookengine.write import Written
from bookengine.write.overview import _handoff_rows


def test_tsv_row_for_a_linked_step_is_not_doubled(tmp_path):
    original = config.site()
    config.configure(replace(original, prose=tmp_path))
    try:
        (tmp_path / 'handoffs.tsv').write_text('P3:2\tP4:1\tthe pot goes to the hall\n', encoding='utf-8')
        steps3 = [Step(process=3, n=1, frm='A', to='B', text='cook'), Step(process=3, n=2, frm='A', to='B', text='hand on, P4:1')]
        book = Book(processes={3: Process(n=3, title='Three', actors={}, steps=steps3),
                               4: Process(n=4, title='Four', actors={}, steps=[Step(process=4, n=1, frm='A', to='B', text='serve')])},
                    norms={}, cases=[], listed={3, 4}, demo_sha='x')
        rows = _handoff_rows(book, None, Written())
        assert [r[2] for r in rows] == ['[step 2](/processes/3/#p3-2) — the pot goes to the hall']
    finally:
        config.configure(original)
