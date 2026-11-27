"""bookengine.write.roadmap: the JSON files, their keys, the base prefix and the pages in Written (design 27.11)."""
import json
import re
from dataclasses import replace

import pytest

from bookengine import config
from bookengine.roadmap import EPIC_KEYS, ITEM_KEYS, MILESTONE_KEYS, OVERVIEW_KEYS, Roadmap, RoadmapLayout
from bookengine.config import route
from bookengine.write import Written
from bookengine.write.roadmap import write_roadmap
from roadmap_fixture import make, style


def _configure(tmp_path, base):
    config.configure(replace(config.site(), data=tmp_path, base=base, roadmap=style()))


@pytest.fixture(autouse=True)
def keep_site(monkeypatch):
    monkeypatch.setattr(config, '_site', config._site)


def _load(tmp_path, name):
    return json.loads((tmp_path / 'roadmap' / name).read_text(encoding='utf-8'))


def test_write_roadmap_keys(tmp_path):
    _configure(tmp_path, '/book')
    w = Written()
    write_roadmap(make(), w)
    assert set(_load(tmp_path, 'index.json')) == OVERVIEW_KEYS
    e01 = _load(tmp_path, 'e01.json')
    assert set(e01) == EPIC_KEYS
    assert all(set(it) == ITEM_KEYS | {'epic'} for it in e01['items'])
    assert all(set(m) == MILESTONE_KEYS for m in _load(tmp_path, 'vehi.json')['rows'])
    assert w.pages['/roadmap/e01/'] == {'p-001', 'p-002', 'p-003'}
    assert w.pages[route('roadmap_milestones')] == {'m-01', 'm-02'}


def test_milestone_links(tmp_path):
    _configure(tmp_path, '')
    write_roadmap(make(), Written())
    m1 = _load(tmp_path, 'vehi.json')['rows'][0]
    assert m1['waits_on_links'] == [{'id': 'P-003', 'title': 'Item 003', 'href': '/roadmap/e01/#p-003'}]
    assert m1['unblocks_links'] == [{'id': 'M-02', 'title': 'Rules published', 'href': route('roadmap_milestones') + '#m-02'}]


@pytest.mark.parametrize('base', ['', '/book'])
def test_write_roadmap_base(tmp_path, base):
    _configure(tmp_path, base)
    write_roadmap(make(), Written())
    index = _load(tmp_path, 'index.json')
    for key in ('gantt_svg', 'people_gantt_svg', 'deps_svg'):
        hrefs = re.findall(r'href="([^"#]*)', index[key])
        assert hrefs and all(h.startswith(f'{base}/roadmap/') for h in hrefs if 'roadmap/' in h), key
        assert not base or 'href="/roadmap/' not in index[key], key
    text = (tmp_path / 'roadmap' / 'e01.json').read_text(encoding='utf-8')
    assert ('"/book/roadmap/' in text) == (base == '/book')


def test_empty_roadmap_writes_empty_lists(tmp_path):
    _configure(tmp_path, '/book')
    rm = Roadmap(layout=RoadmapLayout(stages=[], reserve_after='', gantt_milestones=[], gap_days=3,
                                      holidays=frozenset(), axis_start=make().layout.axis_start,
                                      axis_min_end=make().layout.axis_min_end, reserve_lane='A'))
    write_roadmap(rm, Written())
    assert _load(tmp_path, 'index.json')['epics'] == []
    assert _load(tmp_path, 'vehi.json')['rows'] == []
