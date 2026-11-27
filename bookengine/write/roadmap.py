"""The roadmap's writer (engine roadmap design 27.11): the JSON the roadmap pages render, and their pages, anchors and
hrefs in Written.

Outputs, under site().data / 'roadmap':
  index.json   the overview (schema: OVERVIEW_KEYS), including the three SVGs as strings
  eNN.json     one per epic (schema: EPIC_KEYS, items: ITEM_KEYS + 'epic'), e.g. e09.json
  vehi.json    the outside milestones (schema: MILESTONE_KEYS)
Pages registered: /roadmap/, /roadmap/svyazi/, /roadmap/eNN/ (anchors 'p-NNN'), /roadmap/vehi/ (anchors 'm-NN').
"""
from __future__ import annotations

import json

from bookengine.config import route, site
from bookengine.texts import t
from bookengine.write import with_base_json
from bookengine.roadmap import Roadmap, item_href, deps_map_svg, epic_gaps, gantt_svg, gap_title, people_gantt_svg, short_milestone


def _milestone_links(rm: Roadmap) -> None:
    """Each milestone's waits_on/unblocks ids as links: an item to its anchor on its epic page, a milestone to its row."""
    for m in rm.milestones.values():
        for kind in ('waits_on', 'unblocks'):
            links = []
            for i in m[kind]:
                if i in rm.items:
                    it = rm.items[i]
                    links.append({'id': i, 'title': it['title'],
                                  'href': item_href(rm, it)})
                else:
                    links.append({'id': i, 'title': short_milestone(rm.milestones[i]['milestone']),
                                  'href': route('roadmap_milestones') + '#' + rm.milestones[i]['anchor']})
            m[f'{kind}_links'] = links


def write_roadmap(rm: Roadmap, written) -> None:
    """R1 (JSON) + R2/R4 (fields the pages need). Write index.json, eNN.json, vehi.json under site().data / 'roadmap';
    register every page, anchor and href in written (bookengine.write.Written) so check_links verifies them. The items'
    law references arrive resolved by the content project (href None: no norm page); those are not errors: keep them
    in rm.totals['law_unmatched'] (sorted, unique), the coverage page lists them. Adds the milestones' waits-on/unblocks links."""
    base = site().base
    try:
        svg = gantt_svg(rm)
    except NotImplementedError:
        svg = ''
    if svg and base:
        svg = svg.replace(f'href="{route("roadmap")}', f'href="{base}{route("roadmap")}')
    people_svg = people_gantt_svg(rm)
    deps_svg = deps_map_svg(rm)
    if base:
        deps_svg = deps_svg.replace(f'href="{route("roadmap")}', f'href="{base}{route("roadmap")}')
    # R8: the pauses list for «Links and pauses», by epic in id order, with the reason text and item links
    gaps = [{'epic': eid, 'title': next(e['title'] for e in rm.epics if e['id'] == eid),
             'href': next(e['href'] for e in rm.epics if e['id'] == eid),
             'rows': [{'text': gap_title(rm, g), 'kind': g['kind'],
                       'next_href': item_href(rm, rm.items[g['next']])}
                      for g in gs]}
            for eid, gs in sorted(epic_gaps(rm).items())]
    if base:
        people_svg = people_svg.replace(f'href="{route("roadmap")}', f'href="{base}{route("roadmap")}')
    unmatched = set()
    for it in rm.items.values():
        unmatched.update(r['title'] for r in it['law'] if r['href'] is None)
    rm.totals['law_unmatched'] = sorted(unmatched)

    # R4: the milestone rows' waits-on/unblocks links ({id, title, href}).
    _milestone_links(rm)

    # R3/R5: the drill-down panel's data — one compact entry per item (dated and by-client alike):
    # sp is a number, the page formats it; by-client items carry no dates and the flag fields the
    # by-client card shows (roadmap.flag_blocked for the external-decision flag).
    items_brief = {p: {'title': it['title'], 'summary': it['summary'], 'sp': it['sp'], 'persons': it['persons'],
                       'start': it['start'], 'end': it['end'], 'epic': it['epic'],
                       'by_client': t('notation.by_client_flag') in it['flags'], 'blocked': 'blocked' in it['flags'],
                       'flags': it['flags'],
                       'href': item_href(rm, it)}
                   for p, it in rm.items.items()}

    directory = site().data / 'roadmap'
    directory.mkdir(parents=True, exist_ok=True)
    index = {'totals': rm.totals, 'lanes': rm.lanes, 'people': rm.people, 'epics': rm.epics,
             'markers': rm.markers, 'outside': rm.outside, 'critical': rm.critical,
             'risks_top': [], 'gantt_svg': svg, 'people_gantt_svg': people_svg, 'deps_svg': deps_svg, 'gaps': gaps,
             'items_brief': items_brief}
    (directory / 'index.json').write_text(
        json.dumps(with_base_json(index), ensure_ascii=False, indent=1), encoding='utf-8')
    (directory / 'vehi.json').write_text(
        json.dumps(with_base_json({'rows': [rm.milestones[m] for m in sorted(rm.milestones)]}),
                   ensure_ascii=False, indent=1), encoding='utf-8')
    for epic in rm.epics:
        data = {**epic, 'items': [rm.items[p] for p in epic['items']]}
        (directory / f"{epic['slug']}.json").write_text(
            json.dumps(with_base_json(data), ensure_ascii=False, indent=1), encoding='utf-8')

    written.page(route('roadmap'))
    written.href(route('roadmap'))
    written.page(route('roadmap_links'))
    written.href(route('roadmap_links'))
    written.page(route('roadmap_milestones'), *(rm.milestones[m]['anchor'] for m in sorted(rm.milestones)))
    written.href(route('roadmap_milestones'))
    for m in sorted(rm.milestones):
        for link in rm.milestones[m]['waits_on_links'] + rm.milestones[m]['unblocks_links']:
            written.href(link['href'])
        for ref in rm.milestones[m]['duty_law']:
            if ref['href']:
                written.href(ref['href'])
    for epic in rm.epics:
        written.page(epic['href'], *(rm.items[p]['anchor'] for p in epic['items']))
        written.href(epic['href'])
        for other in epic['waits_on'] + epic['unblocks']:
            written.href(next(e['href'] for e in rm.epics if e['id'] == other))
        for p in epic['items']:
            it = rm.items[p]
            written.href(f"{epic['href']}#{it['anchor']}")
            for kind in ('deps', 'dependants', 'live_after', 'milestones'):
                for link in it[kind]:
                    written.href(link['href'])
            for step in it['steps']:
                written.href(step['href'])
            for ref in it['law']:
                if ref['href']:
                    written.href(ref['href'])
