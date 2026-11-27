"""The borscht roadmap «Opening the borscht kitchen»: the reader fills a clean model that uses every roadmap feature
(borscht plan, Task 5)."""
import datetime as dt

from bookengine.roadmap import EPIC_KEYS, ITEM_KEYS, MILESTONE_KEYS, check_model
from sample.gen.build import load_book
from sample.gen.roadmap import load_roadmap
from sample.gen.roadmap_style import STYLE
from sample_helpers import sample, sample_copy  # noqa: F401 (fixtures)


def _rm():
    from bookengine.write import norm_slugs
    book, _ = load_book()
    rm = load_roadmap(norm_slugs={book.norms[k].title: s for k, s in norm_slugs(book).items()})
    check_model(rm)
    return rm


def test_roadmap_model_clean(sample):
    rm = _rm()
    assert rm.errors == []
    assert all(set(e) == EPIC_KEYS for e in rm.epics)
    assert all(set(it) == ITEM_KEYS | {'epic'} for it in rm.items.values())
    assert all(set(m) == MILESTONE_KEYS - {'waits_on_links', 'unblocks_links'} for m in rm.milestones.values())


def test_features_present(sample):
    rm = _rm()
    by_client = [it for it in rm.items.values() if 'by client' in it['flags']]
    assert len(by_client) == 2 and all(it['start'] is None for it in by_client)
    assert rm.reserve in rm.items and len([s for s in rm.schedule if s['id'].startswith(rm.reserve + '/')]) == 2
    assert {f for it in rm.items.values() for f in it['flags']} == set(STYLE.flags)
    assert {it['risk'] for it in rm.items.values()} == {'H', 'M', 'L'}
    assert len(rm.milestones) == 2
    assert any(m['waits_on'] for m in rm.milestones.values()) and any(m['unblocks'] for m in rm.milestones.values())
    assert len(rm.layout.gantt_milestones) == 2 and len(rm.outside) >= 1
    assert [r['href'] for it in rm.items.values() for r in it['law'] if r['href'] is None] == [None]
    assert any(r['href'] for it in rm.items.values() for r in it['law'])
    assert any(it['steps'] for it in rm.items.values())
    assert rm.critical and all('critical' in rm.items[p]['flags'] for p in rm.critical)


def test_holiday_inside_a_gap(sample):
    """A holiday sits in a pause between two items of one person: the pause holds no other working day."""
    rm = _rm()
    (holiday,) = rm.layout.holidays
    rows = sorted((s for s in rm.schedule if '/' not in s['id']), key=lambda s: (s['person'], s['start']))
    pairs = zip(rows, rows[1:])
    assert any(a['person'] == b['person'] and dt.date.fromisoformat(a['end']) < holiday < dt.date.fromisoformat(b['start'])
               for a, b in pairs)


def test_people_listed(sample):
    rm = _rm()
    assert {s['person'] for s in rm.schedule} <= set(STYLE.people_order)
    assert [p['id'] for p in rm.people] == list(STYLE.people_order)


def test_epic_derivation(sample):
    rm = _rm()
    for e in rm.epics:
        dated = [rm.items[p] for p in e['items'] if rm.items[p]['start']]
        assert e['sp'] == sum(it['sp'] for it in dated)
        assert e['sp_by_demand'] == sum(rm.items[p]['sp'] for p in e['items'] if not rm.items[p]['start'])
        assert (e['start'], e['end']) == (min(it['start'] for it in dated), max(it['end'] for it in dated))


def test_renderers_draw(sample):
    from bookengine.roadmap import deps_map_svg, gantt_svg, people_gantt_svg
    rm = _rm()
    g = gantt_svg(rm)
    assert g.count('data-outside=') == 2 and 'Inspection ≈3 weeks →' in g
    assert all(f'href="/roadmap/{e}/' in g for e in ('e01', 'e02', 'e03', 'e04', 'e05'))
    assert all(f'>{p}<' in people_gantt_svg(rm) or p in people_gantt_svg(rm) for p in ('Head cook', 'Buyer'))
    assert 'P-07' in deps_map_svg(rm) or 'Cook three test batches' in deps_map_svg(rm)


def _copy_rm(sample_copy, mutate):
    import json
    from sample.gen.roadmap import load_roadmap
    p = sample_copy / 'sample/sources/roadmap.json'
    d = json.loads(p.read_text())
    mutate(d)
    p.write_text(json.dumps(d, ensure_ascii=False))
    return load_roadmap()


def test_missing_key_names_file_item_and_key(sample_copy):
    import pytest
    def drop(d):
        del d['epics'][1]['items'][0]['risk']
    with pytest.raises(ValueError, match=r"roadmap\.json: P-03: no «risk»"):
        _copy_rm(sample_copy, drop)


def test_epic_without_dated_items_is_named(sample_copy):
    import pytest
    def undate(d):
        for it in d['epics'][3]['items']:
            it.pop('schedule', None)
            it['flags'] = ['by client']
    with pytest.raises(ValueError, match=r'roadmap\.json: E04: no item has dates'):
        _copy_rm(sample_copy, undate)


def test_unknown_person_is_an_error(sample_copy):
    def stranger(d):
        d['epics'][0]['items'][0]['schedule'][0][0] = 'GUEST'
    rm = _copy_rm(sample_copy, stranger)
    assert any('GUEST' in e for e in rm.errors)


def test_split_keeps_every_point(sample_copy):
    def odd(d):
        d['epics'][4]['items'][1]['sp'] = 7
    rm = _copy_rm(sample_copy, odd)
    assert sorted(int(s['sp']) for s in rm.schedule if s['id'].startswith('P-12/')) == [3, 4]
