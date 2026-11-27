"""sample/sources/roadmap.json → the engine's Roadmap. The JSON holds what a person writes (epics, items with their
schedule rows, outside milestones); everything derivable — dates, people, sizes per epic and lane, links, law and step
references — is derived here, so the model can't disagree with itself."""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from bookengine.config import route, site
from bookengine.model import step_id
from bookengine.roadmap import Roadmap, RoadmapLayout
from bookengine.texts import t
from sample.gen.roadmap_style import AXIS_MIN_END, AXIS_START, RESERVE_LANE, STYLE

LAW = re.compile(r'(?:Kitchen Safety Code, section \d+|House Recipe Book, card \d+)')
STEP = re.compile(r'P(\d+):(\d+)')


def law_refs(text: str, norm_slugs: dict[str, str]) -> list[dict]:
    """Every citation in text → {'title', 'href'}; href None when the book has no such norm page."""
    out, seen = [], set()
    for title in LAW.findall(text):
        if title not in seen:
            seen.add(title)
            out.append({'title': title, 'href': route('norms', norm_slugs[title]) if title in norm_slugs else None})
    return out


def step_refs(steps: list[str]) -> list[dict]:
    out = []
    for s in steps:
        p, k = map(int, STEP.fullmatch(s).groups())
        out.append({'label': s, 'href': f"{route('processes', p)}#{step_id(p, k)}"})
    return out


def load_roadmap(path: Path | None = None, norm_slugs: dict[str, str] | None = None) -> Roadmap:
    """norm_slugs: norm title → its page slug (the book's norm pages)."""
    path = path or site().source_root / 'roadmap.json'
    src = json.loads(path.read_text(encoding='utf-8'))
    try:
        return _derive(src, norm_slugs or {}, path.name)
    except KeyError as k:
        raise ValueError(f'{path.name}: no «{k.args[0]}»') from None


def _need(d: dict, where: str, name: str):
    """d's keys a person must write, or a ValueError naming the file, the item and the key."""
    def get(key):
        if key not in d:
            raise ValueError(f'{name}: {where}: no «{key}»')
        return d[key]
    return get


def _split(sp: int, n: int) -> list[int]:
    """sp shared by n people without losing a point: 7 over 2 → 4, 3."""
    return [sp // n + (1 if i < sp % n else 0) for i in range(n)]


def _derive(src: dict, norm_slugs: dict[str, str], name: str) -> Roadmap:
    rm = Roadmap()
    epic_of, href_of = {}, {}
    for e in src['epics']:
        for it in e['items']:
            epic_of[it['id']] = e['id']
            href_of[it['id']] = f"{route('roadmap', e['id'].lower())}#{it['id'].lower()}"
    titles = {it['id']: it['title'] for e in src['epics'] for it in e['items']}

    def link(pid: str) -> dict:
        return {'id': pid, 'title': titles[pid], 'href': href_of[pid]}

    dependants: dict[str, list[str]] = {}
    for e in src['epics']:
        for it in e['items']:
            for d in it.get('deps', []):
                dependants.setdefault(d, []).append(it['id'])

    for e in src['epics']:
        for it in e['items']:
            need = _need(it, it.get('id', e['id']), name)
            rows = it.get('schedule', [])
            persons = [r[0] for r in rows]
            for (person, start, end), sp in zip(rows, _split(need('sp'), len(rows)) if rows else []):
                rid = f"{it['id']}/{person}" if len(rows) > 1 else it['id']
                rm.schedule.append({'id': rid, 'epic': e['id'], 'person': person, 'sp': str(sp),
                                    'start': start, 'end': end})
            rm.items[it['id']] = {
                'id': it['id'], 'anchor': it['id'].lower(), 'epic': e['id'], 'title': need('title'),
                'summary': need('summary'), 'text': need('text'), 'sp': need('sp'), 'risk': need('risk'),
                'risk_source': it.get('risk_source', ''), 'role': need('role'), 'also': [], 'owner': 'us',
                'flags': list(it.get('flags', [])),
                'start': min((r[1] for r in rows), default=None), 'end': max((r[2] for r in rows), default=None),
                'person': ', '.join(persons) or None, 'persons': persons,
                'deps': [link(d) for d in it.get('deps', [])], 'dependants': [link(d) for d in dependants.get(it['id'], [])],
                'live_after': [],
                'milestones': [{'id': m, 'href': f"{route('roadmap_milestones')}#{m.lower()}"} for m in it.get('milestones', [])],
                'law': law_refs(it['text'], norm_slugs), 'steps': step_refs(it.get('steps', []))}

    unblocks: dict[str, list[str]] = {}
    for e in src['epics']:
        for w in e.get('waits_on', []):
            unblocks.setdefault(w, []).append(e['id'])
    for e in src['epics']:
        ids = [it['id'] for it in e['items']]
        dated = [rm.items[p] for p in ids if rm.items[p]['start']]
        if not dated:
            raise ValueError(f'{name}: {e["id"]}: no item has dates (a schedule row); the Gantt cannot place the epic')
        rm.epics.append({
            'id': e['id'], 'slug': e['id'].lower(), 'href': route('roadmap', e['id'].lower()), 'lane': e['lane'],
            'lane_label': STYLE.lane_labels[e['lane']], 'title': e['title'],
            'start': min(it['start'] for it in dated), 'end': max(it['end'] for it in dated),
            'sp': sum(it['sp'] for it in dated), 'sp_by_demand': sum(rm.items[p]['sp'] for p in ids if not rm.items[p]['start']),
            'people': sorted({pr for it in dated for pr in it['persons']}), 'drivers': [],
            'waits_on': list(e.get('waits_on', [])), 'unblocks': unblocks.get(e['id'], []),
            'milestones': sorted({m['id'] for p in ids for m in rm.items[p]['milestones']}),
            'critical': any('critical' in rm.items[p]['flags'] for p in ids), 'cut_sp': {}, 'items': ids})

    for m in src['milestones']:
        rm.milestones[m['id']] = {**m, 'anchor': m['id'].lower(), 'duty_law': law_refs(m['duty'], norm_slugs)}

    by_client = t('notation.by_client_flag')
    for code, label in STYLE.lane_labels.items():
        ids = [p for e in rm.epics if e['lane'] == code for p in e['items']]
        dated = [rm.items[p] for p in ids if rm.items[p]['start']]
        rm.lanes.append({'code': code, 'label': label,
                         'sp': sum(rm.items[p]['sp'] for p in ids if by_client not in rm.items[p]['flags']),
                         'sp_by_demand': sum(rm.items[p]['sp'] for p in ids if by_client in rm.items[p]['flags']),
                         'items': len(ids), 'start': min((i['start'] for i in dated), default=None),
                         'end': max((i['end'] for i in dated), default=None)})
    for pid in sorted({r['person'] for r in rm.schedule} - set(STYLE.people_order)):
        rm.errors.append(f'{name}: «{pid}» has schedule rows but is not in people_order (roadmap_style.py); '
                         f'the people Gantt would drop their SP')
    for pid in STYLE.people_order:
        rows = [r for r in rm.schedule if r['person'] == pid]
        rm.people.append({'id': pid, 'label': src['people'][pid], 'sp': sum(int(r['sp']) for r in rows),
                          'end': max((r['end'] for r in rows), default=None)})

    rm.reserve = src['reserve']
    rm.markers = list(src['markers'])
    rm.outside = list(src['outside'])
    rm.critical = sorted((p for p, it in rm.items.items() if 'critical' in it['flags']), key=lambda p: rm.items[p]['start'])
    core = [p for p, it in rm.items.items() if by_client not in it['flags'] and p != rm.reserve]
    rm.totals = {'core_sp': sum(rm.items[p]['sp'] for p in core), 'items': len(rm.items), 'epics': len(rm.epics),
                 'reserve_sp': rm.items[rm.reserve]['sp'], 'law_unmatched': [],
                 'start': min(r['start'] for r in rm.schedule), 'end': max(r['end'] for r in rm.schedule)}
    rm.layout = RoadmapLayout(stages=[(s, ids) for s, ids in src['stages']], reserve_after=src['reserve_after'],
                              gantt_milestones=[tuple(g) for g in src['gantt_milestones']], gap_days=src['gap_days'],
                              holidays=frozenset(dt.date.fromisoformat(d) for d in src['holidays']),
                              axis_start=AXIS_START, axis_min_end=AXIS_MIN_END, reserve_lane=RESERVE_LANE)
    return rm
