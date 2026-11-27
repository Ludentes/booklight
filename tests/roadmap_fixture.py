"""A small roadmap for the engine's roadmap tests (engine roadmap design 27.11, *Testing*): three epics in two stages
and two lanes, seven items (a 2-day gap that merges, a 6-day pause, a by-client item, the reserve split over two
people, a cut item, a cross-epic dependency) and two milestones. Fields are as a content project's reader leaves
them: law resolved, milestone texts cleaned, links not yet built."""
import datetime as dt

from bookengine.config import RoadmapStyle
from bookengine.roadmap import Roadmap, RoadmapLayout


def style() -> RoadmapStyle:
    return RoadmapStyle(lane_colors={'A': '#2f6db5', 'B': '#7a4fb0'}, lane_labels={'A': 'Lane A', 'B': 'Lane B'},
                        people_order=('X', 'Y'), outside_arrow='Outside review →',
                        flags=('✂A', 'by client', 'critical'))


def _link(pid: str, epic: str) -> dict:
    return {'id': pid, 'title': f'Item {pid[2:]}', 'href': f'/roadmap/{epic.lower()}/#p-{pid[2:]}'}


def _item(pid, epic, start, end, persons, sp=4, flags=(), deps=(), dependants=(), milestones=()):
    return {'id': pid, 'anchor': f'p-{pid[2:]}', 'epic': epic, 'title': f'Item {pid[2:]}',
            'summary': f'Summary of item {pid[2:]}', 'text': f'Text of item {pid[2:]}', 'sp': sp, 'risk': 'M',
            'risk_source': '', 'role': 'BE', 'also': [], 'owner': 'us', 'flags': list(flags),
            'start': start, 'end': end, 'person': ', '.join(persons) or None, 'persons': list(persons),
            'deps': [_link(*d) for d in deps], 'dependants': [_link(*d) for d in dependants], 'live_after': [],
            'milestones': [{'id': m, 'href': f'/roadmap/vehi/#m-{m[2:]}'} for m in milestones],
            'law': [], 'steps': []}


def _epic(eid, lane, title, items, start, end, sp, people, waits_on=(), unblocks=(), milestones=(), by_demand=0,
          cut_sp=None):
    return {'id': eid, 'slug': eid.lower(), 'href': f'/roadmap/{eid.lower()}/', 'lane': lane,
            'lane_label': f'Lane {lane}', 'title': title, 'start': start, 'end': end, 'sp': sp,
            'sp_by_demand': by_demand, 'people': list(people), 'drivers': [], 'waits_on': list(waits_on),
            'unblocks': list(unblocks), 'milestones': list(milestones), 'critical': False, 'cut_sp': cut_sp or {},
            'items': list(items)}


def _milestone(mid, text, waits_on=(), unblocks=()):
    return {'id': mid, 'anchor': f'm-{mid[2:]}', 'milestone': text, 'party': 'Regulator', 'duty': 'Decision',
            'waits_on': list(waits_on), 'unblocks': list(unblocks), 'lead_time': '30 days', 'payer': '',
            'notes': '', 'duty_law': []}


def make() -> Roadmap:
    items = [
        _item('P-001', 'E01', '2026-12-01', '2026-12-03', ['X'], dependants=[('P-007', 'E03')]),
        _item('P-002', 'E01', '2026-12-06', '2026-12-08', ['X']),
        _item('P-003', 'E01', '2026-12-15', '2026-12-17', ['Y'], milestones=['M-01']),
        _item('P-004', 'E02', None, None, [], sp=8, flags=['by client']),
        _item('P-005', 'E03', '2026-12-28', '2026-12-31', ['X', 'Y'], sp=6),
        _item('P-006', 'E02', '2026-12-01', '2026-12-04', ['Y'], flags=['✂A']),
        _item('P-007', 'E03', '2026-12-21', '2026-12-23', ['X'], deps=[('P-001', 'E01')]),
    ]
    rm = Roadmap()
    rm.items = {it['id']: it for it in items}
    rm.epics = [
        _epic('E01', 'A', 'First epic: foundation', ['P-001', 'P-002', 'P-003'], '2026-12-01', '2026-12-17', 12,
              ['X', 'Y'], unblocks=['E03'], milestones=['M-01']),
        _epic('E02', 'B', 'Second epic', ['P-004', 'P-006'], '2026-12-01', '2026-12-04', 4, ['Y'], by_demand=8,
              cut_sp={'A': 4}),
        _epic('E03', 'A', 'Third epic', ['P-007', 'P-005'], '2026-12-21', '2026-12-31', 10, ['X', 'Y'],
              waits_on=['E01']),
    ]
    rm.milestones = {'M-01': _milestone('M-01', 'Regulator decision (on request)', waits_on=['P-003'],
                                        unblocks=['M-02']),
                     'M-02': _milestone('M-02', 'Rules published')}
    rm.lanes = [{'code': 'A', 'label': 'Lane A', 'sp': 22, 'sp_by_demand': 0, 'items': 5,
                 'start': '2026-12-01', 'end': '2026-12-31'},
                {'code': 'B', 'label': 'Lane B', 'sp': 4, 'sp_by_demand': 8, 'items': 2,
                 'start': '2026-12-01', 'end': '2026-12-04'}]
    rm.people = [{'id': 'X', 'label': 'Person X', 'sp': 18, 'end': '2026-12-31'},
                 {'id': 'Y', 'label': 'Person Y', 'sp': 14, 'end': '2026-12-30'}]
    rm.outside = [{'label': 'Outside review', 'start': '2026-12-10', 'end': '2027-01-10'}]
    rm.totals = {'core_sp': 26, 'items': 7, 'epics': 3, 'reserve_sp': 6, 'law_unmatched': []}
    rm.layout = RoadmapLayout(stages=[('S1', ['E01', 'E02']), ('S2', ['E03'])], reserve_after='S2',
                              gantt_milestones=[('Done', 'P-003')], gap_days=3, holidays=frozenset(),
                              axis_start=dt.date(2026, 11, 30), axis_min_end=dt.date(2027, 1, 31), reserve_lane='A')
    rm.reserve = 'P-005'
    rm.schedule = [
        {'id': 'P-001', 'epic': 'E01', 'person': 'X', 'sp': '4', 'start': '2026-12-01', 'end': '2026-12-03'},
        {'id': 'P-002', 'epic': 'E01', 'person': 'X', 'sp': '4', 'start': '2026-12-06', 'end': '2026-12-08'},
        {'id': 'P-003', 'epic': 'E01', 'person': 'Y', 'sp': '4', 'start': '2026-12-15', 'end': '2026-12-17'},
        {'id': 'P-006', 'epic': 'E02', 'person': 'Y', 'sp': '4', 'start': '2026-12-01', 'end': '2026-12-04'},
        {'id': 'P-007', 'epic': 'E03', 'person': 'X', 'sp': '4', 'start': '2026-12-21', 'end': '2026-12-23'},
        {'id': 'P-005/X', 'epic': 'E03', 'person': 'X', 'sp': '3', 'start': '2026-12-28', 'end': '2026-12-31'},
        {'id': 'P-005/Y', 'epic': 'E03', 'person': 'Y', 'sp': '3', 'start': '2026-12-28', 'end': '2026-12-30'},
    ]
    return rm
