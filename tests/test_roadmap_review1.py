"""Whole-branch review 1 (27.11): the engine renders an unknown lane without a traceback, and every link it builds
follows the reader's epic href and item anchor rather than a fixed convention (/roadmap/eNN/#p-NNN)."""
import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from bookengine import config
from bookengine.roadmap import deps_map_svg, gantt_svg, law_unmatched_items, people_gantt_svg
from bookengine.write import Written
from bookengine.write.roadmap import write_roadmap
from roadmap_fixture import make, style

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def keep_site(monkeypatch, tmp_path):
    monkeypatch.setattr(config, '_site', config._site)
    config.configure(replace(config.site(), data=tmp_path, base='', roadmap=style()))


def test_unknown_lane_renders():
    rm = make()
    rm.epics[0]['lane'] = 'C'
    for render in (gantt_svg, people_gantt_svg, deps_map_svg):
        assert render(rm).startswith('<svg')


def _renamed():
    """E01 lives at /roadmap/foundation/, its items' anchors are work-NNN."""
    rm = make()
    e01 = rm.epics[0]
    e01['slug'], e01['href'] = 'foundation', '/roadmap/foundation/'
    for p in e01['items']:
        rm.items[p]['anchor'] = f'work-{p[2:]}'
    for it in rm.items.values():   # the reader's own links (deps, dependants) follow its names too
        for link in it['deps'] + it['dependants']:
            link['href'] = link['href'].replace('/roadmap/e01/#p-', '/roadmap/foundation/#work-')
    rm.items['P-001']['law'] = [{'title': 'Law 1', 'href': None}]
    return rm


def test_links_follow_epic_href_and_anchor(tmp_path):
    rm = _renamed()
    written = Written()
    write_roadmap(rm, written)
    out = '\n'.join(p.read_text(encoding='utf-8') for p in (tmp_path / 'roadmap').glob('*.json'))
    assert '/roadmap/e01/' not in out
    assert '/roadmap/foundation/#work-001' in out
    assert '/roadmap/foundation/' in written.hrefs


def test_law_unmatched_uses_anchor():
    assert law_unmatched_items(_renamed()) == [
        {'title': 'Law 1', 'items': [{'id': 'P-001', 'href': '/roadmap/foundation/#work-001'}]}]


def test_epic_page_takes_milestone_hrefs_from_the_data():
    src = (ROOT / 'site/components/RoadmapEpic.astro').read_text(encoding='utf-8')
    assert '#m-${' not in src, 'RoadmapEpic rebuilds milestone anchors instead of using the hrefs it is given'
