"""bookengine.roadmap: check_model and the three renderers, on the fixture (engine roadmap design 27.11, *Testing*)."""
import copy
import re
from dataclasses import replace

import pytest

from bookengine import config
from bookengine.roadmap import (Roadmap, RoadmapLayout, check_model, deps_map_svg, gantt_svg, people_gantt_svg)
from roadmap_fixture import make, style


@pytest.fixture(autouse=True)
def styled(monkeypatch):
    monkeypatch.setattr(config, '_site', config._site)
    config.configure(replace(config.site(), roadmap=style()))


def test_check_model_clean():
    rm = make()
    check_model(rm)
    assert rm.errors == []


def _two_epics(rm):
    rm.epics[1]['items'].append('P-001')


def _no_epic(rm):
    rm.epics[1]['items'].remove('P-006')


def _by_client_dated(rm):
    rm.items['P-004']['start'] = '2026-12-01'


def _dated_without_dates(rm):
    rm.items['P-006']['start'] = None


def _dangling_dep(rm):
    rm.items['P-007']['deps'].append({'id': 'P-999', 'title': 'No such', 'href': '/roadmap/e01/#p-999'})


def _dangling_milestone(rm):
    rm.items['P-003']['milestones'].append({'id': 'M-99', 'href': '/roadmap/vehi/#m-99'})


def _people_comma(rm):
    rm.epics[0]['people'] = ['X, Y']


@pytest.mark.parametrize('broken', [_two_epics, _no_epic, _by_client_dated, _dated_without_dates, _dangling_dep,
                                    _dangling_milestone, _people_comma])
def test_check_model_reports_each_kind(broken):
    rm = make()
    broken(rm)
    check_model(rm)
    assert len(rm.errors) == 1, rm.errors


def test_lane_missing_from_style():
    rm = make()
    rm.epics[1]['lane'] = 'C'
    check_model(rm)
    assert len(rm.errors) == 1 and 'C' in rm.errors[0]


def _segments(svg: str, epic: str) -> list[str]:
    return re.findall(rf'class="seg" data-epic="{epic}" data-items="([^"]*)"', svg)


def test_gantt_segments():
    svg = gantt_svg(make())
    assert _segments(svg, 'E01') == ['P-001 P-002', 'P-003']
    assert svg.index('>S2<') < svg.index('>Reserve<')
    assert _segments(svg, 'RES') == ['P-005']
    assert 'done if the client chooses it' not in svg   # E02 has a dated item, so no by-client row for it
    assert 'Outside review →' in svg


def test_gantt_by_client_epic_has_no_bar():
    rm = make()
    rm.epics[1]['items'].remove('P-006')
    del rm.items['P-006']
    svg = gantt_svg(rm)
    assert _segments(svg, 'E02') == [] and 'done if the client chooses it' in svg


def test_gantt_without_reserve():
    rm = make()
    rm.reserve = None
    rm.epics[2]['items'].remove('P-005')
    del rm.items['P-005']
    rm.schedule = [r for r in rm.schedule if not r['id'].startswith('P-005')]
    svg = gantt_svg(rm)
    assert 'Reserve' not in svg and _segments(svg, 'RES') == []


def test_people_gantt_rows():
    svg = people_gantt_svg(make())
    assert 'Person X' in svg and 'Person Y' in svg
    assert svg.count('class="pg-reserve"') == 2


def test_deps_map_one_arrow():
    svg = deps_map_svg(make())
    assert re.findall(r'data-edge="([^"]*)"', svg) == ['E01>E03']


def test_empty_roadmap():
    rm = Roadmap(layout=RoadmapLayout(stages=[], reserve_after='', gantt_milestones=[], gap_days=3,
                                      holidays=frozenset(), axis_start=make().layout.axis_start,
                                      axis_min_end=make().layout.axis_min_end, reserve_lane='A'))
    for render in (gantt_svg, people_gantt_svg, deps_map_svg):
        assert render(copy.deepcopy(rm)).startswith('<svg')
