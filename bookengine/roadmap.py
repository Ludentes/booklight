"""The roadmap's model, model checks and renderers (engine roadmap design 27.11, docs/specs in the engine repo).

A content project's reader fills a Roadmap; check_model checks what needs only the
model; the renderers draw the stage Gantt, the people Gantt and the dependency map as SVG strings, with hrefs as root
paths (bookengine.write.roadmap adds the base). Colours, labels and the people order come from Site.roadmap
(roadmap_style()); stages, the axis and the reserve from rm.layout and rm.reserve.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from xml.sax.saxutils import escape as _esc

from bookengine.config import roadmap_style
from bookengine.texts import t, tn


def _attr(s: str) -> str:
    """Text for an SVG attribute value: escape() plus the double quote."""
    return _esc(s, {'"': '&quot;'})

OVERVIEW_KEYS = {'totals', 'lanes', 'people', 'epics', 'markers', 'outside', 'critical', 'risks_top', 'gantt_svg',
                 'people_gantt_svg', 'items_brief', 'deps_svg', 'gaps'}
EPIC_KEYS = {'id', 'slug', 'href', 'lane', 'lane_label', 'title', 'start', 'end', 'sp', 'sp_by_demand', 'people',
             'drivers', 'waits_on', 'unblocks', 'milestones', 'critical', 'cut_sp', 'items'}
ITEM_KEYS = {'id', 'anchor', 'title', 'summary', 'text', 'sp', 'risk', 'risk_source', 'role', 'also', 'owner',
             'flags', 'start', 'end', 'person', 'persons', 'deps', 'dependants', 'live_after', 'milestones',
             'law', 'steps'}
MILESTONE_KEYS = {'id', 'anchor', 'milestone', 'party', 'duty', 'waits_on', 'unblocks', 'lead_time', 'payer',
                  'notes', 'waits_on_links', 'unblocks_links', 'duty_law'}




def segment_owner(items: list[dict], owners: dict) -> str:
    """A bar segment's owner: the one its items share, else the first owner the content project lists (its «ours»)."""
    common = {i['owner'] for i in items}
    if len(common) == 1:
        return common.pop()
    return next(iter(owners), items[0]['owner'] if items else '')

def pop(n: int) -> str:
    """A size in the roadmap's estimate unit (SP, story points, by default), with the locale's plural (roadmap.pop)."""
    return tn('roadmap.pop', n)


def two_numbers(own: int, by_client: int) -> str:
    """R5. The one form for the two numbers: our own estimate first; the by-client part, only when above 0
    (roadmap.two_numbers: «8 SP + 47 by client choice»). The two are never merged. Mirrors
    site/components/roadmap-format.ts's formatter().twoNumbers (tests/test_roadmap_format.py proves they agree)."""
    return t('roadmap.two_numbers', own=pop(own), by_client=by_client) if by_client > 0 else pop(own)


def short_epic(title: str) -> str:
    """The epic label: the title cut at its first «:» or «—» (the cut the stage Gantt's labels use)."""
    return title.split(':')[0].split('—')[0].strip()


@dataclass
class RoadmapLayout:
    """What the renderers group and scale by: the stages, the reserve row, the diamonds, the merge rule and the axis."""
    stages: list            # [(stage title, [epic ids])], the stage Gantt's sections in order
    reserve_after: str      # the stage title the reserve row follows
    gantt_milestones: list  # [(label, item id)]: diamonds on the item's end date
    gap_days: int           # item spans closer than this merge into one bar segment
    holidays: frozenset     # non-working dates: a pause holding only these joins too
    axis_start: dt.date     # the date axis starts here (a Monday)
    axis_min_end: dt.date   # the axis runs at least to here, else a week past the latest end
    reserve_lane: str       # the lane whose colour the reserve row takes


def joins(layout: RoadmapLayout, prev_end, start) -> bool:
    """True when a span starting at `start` joins the segment ending at `prev_end` (exclusive): the pause is at most
    gap_days calendar days, or holds no working day at all."""
    a = prev_end.date() if isinstance(prev_end, dt.datetime) else prev_end
    b = start.date() if isinstance(start, dt.datetime) else start
    if (b - a).days <= layout.gap_days:
        return True
    return not any((a + dt.timedelta(days=i)).weekday() < 5 and a + dt.timedelta(days=i) not in layout.holidays
                   for i in range((b - a).days))


@dataclass
class Roadmap:
    """The joined model. Item and epic dicts carry the JSON fields (without base-prefixed hrefs)."""
    epics: list[dict] = field(default_factory=list)
    items: dict[str, dict] = field(default_factory=dict)       # 'P-091' -> item dict (ITEM_KEYS + 'epic')
    milestones: dict[str, dict] = field(default_factory=dict)  # 'M-25' -> milestone dict
    totals: dict = field(default_factory=dict)
    lanes: list[dict] = field(default_factory=list)
    people: list[dict] = field(default_factory=list)
    markers: list[dict] = field(default_factory=list)          # {'label', 'date', 'kind'}
    outside: list[dict] = field(default_factory=list)          # {'label', 'start', 'end'}
    critical: list[str] = field(default_factory=list)          # item ids on the critical chain, in order
    errors: list[str] = field(default_factory=list)
    # never written to JSON (engine roadmap design 27.11):
    layout: RoadmapLayout | None = None                         # stages, axis, reserve row (the renderers)
    reserve: str | None = None                                 # the reserve item's id: its own Gantt row
    schedule: list[dict] = field(default_factory=list)         # raw schedule rows (id, epic, person, sp, start, end), reserve per person


def short_milestone(text: str) -> str:
    """R4. The short form of a milestone's text for a link label: up to the first «(», «;» or «,»,
    cut to 60 characters with «…» (at a word boundary)."""
    t = re.split(r'[(;,]', text, 1)[0].strip().rstrip(' ,;:.')
    if len(t) > 60:
        cut = t[:60]
        if ' ' in cut[1:]:
            cut = cut[:cut.rindex(' ')]
        t = cut.rstrip(' ,;:.') + '…'
    return t


def item_href(rm: 'Roadmap', it: dict) -> str:
    """The item's link: its epic's href plus its anchor, both as the reader set them."""
    return next(e['href'] for e in rm.epics if e['id'] == it['epic']) + '#' + it['anchor']


def lane_color(lane: str) -> str:
    """The lane's colour; a lane missing from Site.roadmap (check_model reports it) draws grey, not a traceback."""
    return roadmap_style().lane_colors.get(lane, '#888888')


def lane_label(lane: str) -> str:
    return roadmap_style().lane_labels.get(lane, lane)


def check_model(rm: Roadmap) -> None:
    """Append to rm.errors what needs only the model: an item missing from every epic or listed twice; a by-client item
    with dates, or another item without them; an item or link without a short title; a link to an item, milestone or
    epic that doesn't exist; a comma in an epic's people (two people, not one id); an epic whose lane has no colour in
    Site.roadmap. The content project checks the model against its own sources. Messages: roadmap.msg.*."""
    epic_ids = {e['id'] for e in rm.epics}
    listed = [p for e in rm.epics for p in e['items']]
    for p in sorted(set(listed) - set(rm.items)):
        rm.errors.append(t('roadmap.msg.item_not_in_model', p=p))
    for p in sorted(set(rm.items) - set(listed)):
        rm.errors.append(t('roadmap.msg.item_no_epic', p=p))
    for p in sorted({p for p in listed if listed.count(p) > 1}):
        rm.errors.append(t('roadmap.msg.item_twice', p=p))
    # R5: a by-client item has no dates; every other item is scheduled (the reserve merges its two rows)
    for p, it in rm.items.items():
        if t('notation.by_client_flag') in it['flags']:
            if it['start'] is not None or it['end'] is not None:
                rm.errors.append(t('roadmap.msg.by_client_dated', p=p))
        elif it['start'] is None or it['end'] is None:
            rm.errors.append(t('roadmap.msg.undated', p=p))
    for p, it in rm.items.items():
        if not it['title'].strip():
            rm.errors.append(t('roadmap.msg.no_title', p=p))
        for kind in ('deps', 'dependants', 'live_after'):
            for link in it[kind]:
                if not link['title'].strip():
                    rm.errors.append(t('roadmap.msg.link_no_title', p=p, kind=kind, id=link['id']))
        for kind in ('deps', 'dependants', 'live_after'):
            for link in it[kind]:
                if link['id'] not in rm.items:
                    rm.errors.append(t('roadmap.msg.link_missing', p=p, kind=kind, id=link['id']))
        for link in it['milestones']:
            if link['id'] not in rm.milestones:
                rm.errors.append(t('roadmap.msg.milestone_missing', p=p, id=link['id']))
    lane_colors = roadmap_style().lane_colors
    for epic in rm.epics:
        if epic['lane'] not in lane_colors:
            rm.errors.append(t('roadmap.msg.lane_colour', id=epic['id'], lane=epic['lane']))
        for pr in epic['people']:
            if ',' in pr:
                rm.errors.append(t('roadmap.msg.two_people', id=epic['id'], value=pr))
        for other in epic['waits_on'] + epic['unblocks']:
            if other not in epic_ids:
                rm.errors.append(t('roadmap.msg.epic_missing', id=epic['id'], other=other))
    for mid, m in rm.milestones.items():
        for other in m['waits_on'] + m['unblocks']:
            if other not in rm.items and other not in rm.milestones:
                rm.errors.append(t('roadmap.msg.milestone_link_missing', id=mid, other=other))


def gantt_svg(rm: Roadmap) -> str:
    """R3. The interactive epic Gantt as one SVG string, drawn by Python (no chart library): rows grouped by
    the roadmap's logical stages (rm.layout.stages), bars segmented per item spans (joins()) with a
    faint first-to-last line, lane colours with a legend, milestones as diamonds, the first outside step as a
    dashed arrow and a Monday date axis. Every segment is an <a> to its first item with
    data-epic/data-items/data-cut/data-risk/data-owner for the drill-down panel; every epic label links to its
    page and carries data-epic so a click opens the same panel for the whole epic (R5). Hrefs are root paths;
    write_roadmap adds the base."""
    st = rm.layout
    ep = {e['id']: e for e in rm.epics}
    gaps = epic_gaps(rm)

    def segs_of(eid: str) -> list:
        return epic_segments(rm, eid)

    ondemand = [eid for eid in ep if not segs_of(eid)]
    rows: list = []                                     # (kind, payload)
    for title, eids in st.stages:
        dated = sorted((e for e in eids if e not in ondemand), key=lambda e: (segs_of(e)[0][0], segs_of(e)[-1][1]))
        if not dated:
            continue                                    # a stage whose epics are all by-client: nothing to draw
        rows.append(('stage', title))
        rows += [('epic', e) for e in dated]
        if title == st.reserve_after and rm.reserve:
            rows.append(('stage', t('roadmap.reserve')))
            rows.append(('res', None))
    if ondemand:
        rows.append(('stage', t('roadmap.by_client_stage')))
        rows += [('od', e) for e in ondemand]
    rows.append(('stage', t('roadmap.milestones')))
    rows += [('ms', m) for m in sorted(st.gantt_milestones, key=lambda m: rm.items[m[1]]['end'])]
    rows.append(('stage', t('roadmap.outside')))
    rows += [('out', i) for i in range(len(rm.outside))]

    # geometry
    W, LEFT, PAD_R = 1880, 430, 16   # drawn at real size in a horizontal scroll box
    ROW_H, BAR_H = 26, 13
    x0 = rm.layout.axis_start
    latest = max((dt.date.fromisoformat(it['end']) for it in rm.items.values() if it['end']),
                 default=rm.layout.axis_start)   # an empty roadmap: the axis alone
    x1 = max(rm.layout.axis_min_end, latest + dt.timedelta(days=7))
    px = (W - LEFT - PAD_R) / (x1 - x0).days

    def X(d: dt.date) -> float:
        return LEFT + (d - x0).days * px

    TOP = 30
    plot_h = len(rows) * ROW_H
    axis_y = TOP + plot_h
    H = axis_y + 30                                     # tick labels
    lg_y = H + 22                                       # legend
    H = lg_y + 8

    def fit(text: str, days: float) -> str:
        """Cut a segment label to the room before the next segment: ~1.9 characters per day at the 9px font."""
        room = max(int(days * px / 5.3) - 1, 3)
        return text if len(text) <= room else text[:room - 1].rstrip(' ,;') + '…'

    def seg_a(items: list, eclass: str) -> str:
        """One segment as a linked <a> with the drill-down data attributes and a <title> listing its items."""
        its = [rm.items[p] for p in items]
        color = lane_color(rm.layout.reserve_lane if eclass == 'RES' else ep[its[0]['epic']]['lane'])
        s0 = min(dt.date.fromisoformat(i['start']) for i in its)
        s1 = max(dt.date.fromisoformat(i['end']) for i in its) + dt.timedelta(days=1)
        href = item_href(rm, its[0])
        cuts = [f for p in items for f in rm.items[p]['flags'] if f.startswith('✂')]
        risks = [i['risk'] for i in its if i['risk'] in ('H', 'M', 'L')]
        risk = min(risks, key=('H', 'M', 'L').index) if risks else ''
        owner = segment_owner(its, roadmap_style().codes.get('owner', {}))
        titles = '<title>' + _esc('\n'.join(f"{i['id']} {i['title']} · {pop(i['sp'])}" for i in its)) + '</title>'
        attrs = (f'href="{href}" class="seg" data-epic="{eclass}" data-items="{" ".join(items)}" '
                 f'data-cut="{" ".join(cuts)}" data-risk="{risk}" data-owner="{owner}" '
                 f'data-start="{s0.isoformat()}" data-end="{(s1 - dt.timedelta(days=1)).isoformat()}"')
        return (f'<a {attrs}>{titles}<rect x="{X(s0):.1f}" y="{{y}}" width="{(X(s1) - X(s0)):.1f}" '
                f'height="{BAR_H}" rx="2" fill="{color}" /></a>'), s0, s1

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" class="rm-gantt-svg" role="img" '
        f'aria-label="{_attr(t("roadmap.gantt_aria"))}">',
        '<defs><marker id="rm-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        'orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#999" /></marker></defs>']

    for i, (kind, val) in enumerate(rows):
        y = TOP + i * ROW_H
        yc = y + ROW_H / 2
        if kind == 'stage':
            out.append(f'<rect x="0" y="{y}" width="{W}" height="{ROW_H}" class="g-band" />')
            out.append(f'<text x="{LEFT + 6}" y="{yc + 4}" class="g-stage">{_esc(str(val))}</text>')
            continue
        if kind == 'epic':
            e = ep[val]
            label = f"{val} {short_epic(e['title'])} · {two_numbers(e['sp'], e['sp_by_demand'])}"
            out.append(f'<a href="{e["href"]}" class="rm-epic-label" data-epic="{val}">'
                       f'<text x="{LEFT - 8}" y="{yc + 3.5}" text-anchor="end" '
                       f'class="g-epic">{_esc(label)}</text></a>')
            color = lane_color(e['lane'])
            spans = segs_of(val)
            out.append(f'<line x1="{X(spans[0][0]):.1f}" y1="{yc}" x2="{X(spans[-1][1]):.1f}" y2="{yc}" '
                       f'stroke="{color}" stroke-opacity="0.35" stroke-width="2" />')
            for g in gaps.get(val, []):          # R8: why the bar pauses — hover for the reason
                g0, g1 = dt.date.fromisoformat(g['start']), dt.date.fromisoformat(g['end'])
                out.append(f'<g class="g-gap"><title>{_esc(gap_title(rm, g))}</title>'
                           f'<rect x="{X(g0):.1f}" y="{yc - BAR_H / 2:.1f}" width="{X(g1) - X(g0):.1f}" '
                           f'height="{BAR_H}" /></g>')
            for j, (s0, s1, ks) in enumerate(spans):
                a, _, _ = seg_a(ks, val)
                out.append(a.replace('{y}', f'{yc - BAR_H / 2:.1f}'))
                nxt = spans[j + 1][0] if j + 1 < len(spans) else x1
                names = '; '.join(dict.fromkeys(rm.items[p]['title'] for p in ks))
                out.append(f'<text x="{X(s0):.1f}" y="{yc - BAR_H / 2 - 3:.1f}" class="g-seg-label">'
                           f'{_esc(fit(names, (nxt - s0).days))}</text>')
        elif kind == 'res':
            it = rm.items[rm.reserve]
            label = t('roadmap.reserve_label', sp=pop(it['sp']))
            out.append(f'<text x="{LEFT - 8}" y="{yc + 3.5}" text-anchor="end" class="g-epic">'
                       f'{_esc(label)}</text>')
            a, _, _ = seg_a([rm.reserve], 'RES')
            out.append(a.replace('{y}', f'{yc - BAR_H / 2:.1f}'))
        elif kind == 'od':
            e = ep[val]
            label = f"{val} {short_epic(e['title'])} · {two_numbers(e['sp'], e['sp_by_demand'])}"
            out.append(f'<a href="{e["href"]}" class="rm-epic-label" data-epic="{val}">'
                       f'<text x="{LEFT - 8}" y="{yc + 3.5}" text-anchor="end" '
                       f'class="g-epic">{_esc(label)}</text></a>')
            out.append(f'<text x="{LEFT + 6}" y="{yc + 3.5}" class="g-od">{_esc(t("roadmap.by_client_note"))}</text>')
        elif kind == 'ms':
            label, pid = val
            it = rm.items[pid]
            d = dt.date.fromisoformat(it['end'])
            xm = X(d) + px / 2
            href = item_href(rm, it)
            out.append(f'<a href="{href}" class="g-ms-a"><path d="M {xm:.1f} {yc - 6} L {xm + 5.5:.1f} {yc} '
                       f'L {xm:.1f} {yc + 6} L {xm - 5.5:.1f} {yc} Z" class="g-ms" />'
                       f'<text x="{xm + 9:.1f}" y="{yc + 3.5}" class="g-ms-label">'
                       f'{_esc(f"{label} · {d:%d.%m}")}</text></a>')
        elif val == 0:  # the first outside step: an arrow with Site.roadmap.outside_arrow
            step = rm.outside[0]
            s0 = dt.date.fromisoformat(step['start'])
            out.append(f'<g data-outside="0"><line x1="{X(s0):.1f}" y1="{yc}" x2="{X(x1) - 4:.1f}" y2="{yc}" '
                       f'class="g-out" marker-end="url(#rm-arrow)" />'
                       f'<text x="{X(s0):.1f}" y="{yc - 8:.1f}" class="g-out-label">'
                       f'{_esc(roadmap_style().outside_arrow)}</text></g>')
        else:  # a further outside step — label on the left (full text in <title>), dashed box on its dates, arrow past the edge
            step = rm.outside[val]
            s0 = dt.date.fromisoformat(step['start'])
            s1 = dt.date.fromisoformat(step['end']) + dt.timedelta(days=1)
            short = step['label'] if len(step['label']) <= 62 else step['label'][:61].rstrip(' ,;—') + '…'
            dates = f"{s0:%d.%m}–{s1 - dt.timedelta(days=1):%d.%m.%Y}"
            part = [f'<g data-outside="{val}"><title>{_esc(step["label"] + " · " + dates)}</title>',
                    f'<text x="{LEFT - 8}" y="{yc + 3.5}" text-anchor="end" class="g-epic">{_esc(short)}</text>']
            if s0 < x1:
                xa, xb = X(s0), min(X(s1), X(x1) - 4)
                part.append(f'<rect x="{xa:.1f}" y="{yc - BAR_H / 2:.1f}" width="{max(xb - xa, 3):.1f}" '
                            f'height="{BAR_H}" rx="2" class="g-out-box" />')
                if s1 > x1:
                    part.append(f'<line x1="{xb:.1f}" y1="{yc}" x2="{X(x1) - 2:.1f}" y2="{yc}" class="g-out" '
                                f'marker-end="url(#rm-arrow)" />')
                part.append(f'<text x="{xa + 4:.1f}" y="{yc + 3.5}" class="g-out-dates">{_esc(dates)}</text>')
            part.append('</g>')
            out.append(''.join(part))

    # date axis: a gridline and «dd.mm» every second Monday from 30.11.2026
    tick = x0
    while tick <= x1:
        out.append(f'<line x1="{X(tick):.1f}" y1="{TOP}" x2="{X(tick):.1f}" y2="{axis_y}" class="g-grid" />')
        out.append(f'<text x="{X(tick):.1f}" y="{axis_y + 16}" text-anchor="middle" class="g-tick">'
                   f'{tick:%d.%m}</text>')
        tick += dt.timedelta(days=14)

    # legend of the six lanes
    legend, lx = [], (W - sum(16 + 6.6 * len(lane_label(k)) + 22 for k in roadmap_style().lane_colors)) / 2
    for k, color in roadmap_style().lane_colors.items():
        legend.append(f'<rect x="{lx:.1f}" y="{lg_y - 9}" width="10" height="10" rx="2" fill="{color}" />')
        legend.append(f'<text x="{lx + 15:.1f}" y="{lg_y}" class="g-lg-label">{lane_label(k)}</text>')
        lx += 16 + 6.6 * len(lane_label(k)) + 22
    out += legend
    out.append('</svg>')
    return '\n'.join(out)




def people_gantt_svg(rm: Roadmap) -> str:
    """R6. The people Gantt as one SVG string: one row per person of people_order (the consultant's lane is not
    drawn), one bar per row of rm.schedule on its dates [start, end+1d), coloured by the item's
    lane, linked to the item on its epic page, with a <title> naming the item, its size and dates. Consecutive
    bars alternate between two tracks so bars sharing a day stay readable. The reserve's per-person rows are
    drawn faint; a zero-length reserve row is skipped. Same date range as gantt_svg, so the two charts align."""
    people_order = roadmap_style().people_order
    rows = [r for r in rm.schedule if r['person'] in people_order and r['start'] <= r['end']]
    ep = {e['id']: e for e in rm.epics}
    label_of = {p['id']: p for p in rm.people}

    W, LEFT, PAD_R = 1880, 430, 16
    ROW_H, TRACK_H, BAR_H = 54, 22, 18
    x0 = rm.layout.axis_start
    latest = max((dt.date.fromisoformat(it['end']) for it in rm.items.values() if it['end']),
                 default=rm.layout.axis_start)   # an empty roadmap: the axis alone
    x1 = max(rm.layout.axis_min_end, latest + dt.timedelta(days=7))
    px = (W - LEFT - PAD_R) / (x1 - x0).days

    def X(d: dt.date) -> float:
        return LEFT + (d - x0).days * px

    TOP = 30
    axis_y = TOP + len(people_order) * ROW_H
    lg_y = axis_y + 52
    H = lg_y + 8
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" class="rm-people-svg" role="img" '
           f'data-px-per-day="{px:.4f}" '
           f'aria-label="{_attr(t("roadmap.people_aria"))}">']
    tick = x0
    while tick <= x1:
        out.append(f'<line x1="{X(tick):.1f}" y1="{TOP}" x2="{X(tick):.1f}" y2="{axis_y}" class="pg-grid" />')
        out.append(f'<text x="{X(tick):.1f}" y="{axis_y + 16}" text-anchor="middle" class="pg-tick">'
                   f'{tick:%d.%m}</text>')
        tick += dt.timedelta(days=14)
    lanes_used = []
    for i, person in enumerate(people_order):
        y = TOP + i * ROW_H
        if i % 2:
            out.append(f'<rect x="0" y="{y}" width="{W}" height="{ROW_H}" class="pg-band" />')
        info = label_of.get(person, {'label': person, 'sp': 0})
        mine = sorted((r for r in rows if r['person'] == person), key=lambda r: (r['start'], r['end']))
        end = max((r['end'] for r in mine), default=None)
        name, _, roles = info['label'].partition(':')
        lines = [(name, 'pg-person')] + ([(roles.strip(), 'pg-person-sub')] if roles.strip() else [])
        total = pop(sum(int(r['sp']) for r in mine))
        until = t('roadmap.until', date=f'{dt.date.fromisoformat(end):%d.%m.%Y}') if end else ''
        lines.append((total + (f' · {until}' if end else ''), 'pg-person-sub'))
        ys = [y + 18, y + 32, y + 46] if len(lines) == 3 else [y + 22, y + 39]
        out.append(f'<g data-person-row="{person}">' + ''.join(
            f'<text x="{LEFT - 8}" y="{yy}" text-anchor="end" class="{cls}">{_esc(t)}</text>'
            for (t, cls), yy in zip(lines, ys)) + '</g>')
        for j, r in enumerate(mine):
            pid = r['id'].split('/')[0]
            it = rm.items[pid]
            lane = ep[it['epic']]['lane']
            if lane not in lanes_used:
                lanes_used.append(lane)
            s0 = dt.date.fromisoformat(r['start'])
            s1 = dt.date.fromisoformat(r['end']) + dt.timedelta(days=1)
            by = y + 6 + (j % 2) * TRACK_H
            title = f"{pid} {it['title']} · {pop(int(r['sp']))} · {s0:%d.%m}–{s1 - dt.timedelta(days=1):%d.%m}"
            href = item_href(rm, it)
            faint = ' class="pg-reserve"' if pid == rm.reserve else ''
            wpx = X(s1) - X(s0)
            out.append(f'<a href="{href}" class="pg-bar" data-row="{r["id"]}" data-person="{person}" '
                       f'data-start="{r["start"]}" data-end="{r["end"]}"><title>{_esc(title)}</title>'
                       f'<rect x="{X(s0):.1f}" y="{by:.1f}" width="{wpx:.1f}" height="{BAR_H}" rx="2" '
                       f'fill="{lane_color(lane)}"{faint} />'
                       + (f'<text x="{X(s0) + 3:.1f}" y="{by + 13:.1f}" class="pg-id">{pid[2:]}</text>'
                          if wpx >= 24 else '') + '</a>')
    legend, lx = [], (W - sum(16 + 6.6 * len(lane_label(k)) + 22 for k in lanes_used)) / 2
    for k in [k for k in roadmap_style().lane_colors if k in lanes_used]:
        legend.append(f'<rect x="{lx:.1f}" y="{lg_y - 9}" width="10" height="10" rx="2" fill="{lane_color(k)}" />')
        legend.append(f'<text x="{lx + 15:.1f}" y="{lg_y}" class="pg-lg-label">{lane_label(k)}</text>')
        lx += 16 + 6.6 * len(lane_label(k)) + 22
    out += legend
    out.append('</svg>')
    return '\n'.join(out)



def epic_segments(rm: Roadmap, eid: str) -> list:
    """The epic's bar segments: its dated items' spans [start, end+1d), sorted, spans joined when joins()
    says so (a pause of at most layout.gap_days, or one with no working day); the reserve item never joins its epic's bar (it is the reserve row).
    -> [[start, end_exclusive, [item ids]], ...]"""
    st = rm.layout
    epic = next(e for e in rm.epics if e['id'] == eid)
    ps = [p for p in epic['items'] if rm.items[p]['start'] and p != rm.reserve]
    spans = sorted((dt.date.fromisoformat(rm.items[p]['start']),
                    dt.date.fromisoformat(rm.items[p]['end']) + dt.timedelta(days=1), p) for p in ps)
    merged = []
    for a, b, p in spans:
        if merged and joins(st, merged[-1][1], a):
            merged[-1][1] = max(merged[-1][1], b)
            merged[-1][2].append(p)
        else:
            merged.append([a, b, [p]])
    return merged


def epic_gaps(rm: Roadmap) -> dict[str, list[dict]]:
    """R8. Why an epic's bar pauses. For each pause between two bar segments, the
    epic's next item (the earliest start in the next segment) could not start earlier because either
      'waits' — a dependency of it ends inside the pause (on: those dependencies, latest first), or
      'busy'  — its person works on other epics through the pause (on: those items, in start order).
    -> {epic id: [{'start', 'end' (exclusive), 'kind', 'on', 'next'}]}"""
    people = {p['id']: p['label'] for p in rm.people}
    out: dict[str, list[dict]] = {}
    for e in rm.epics:
        segs = epic_segments(rm, e['id'])
        for (a0, a1, _), (b0, b1, ks) in zip(segs, segs[1:]):
            nxt = min(ks, key=lambda p: (rm.items[p]['start'], p))
            it = rm.items[nxt]
            late = [d['id'] for d in it['deps'] if d['id'] in rm.items and rm.items[d['id']]['end']
                    and dt.date.fromisoformat(rm.items[d['id']]['end']) >= a1]
            if late:
                late.sort(key=lambda d: (rm.items[d]['end'], d), reverse=True)
                g = {'kind': 'waits', 'on': late}
            else:
                busy = [q for q, o in rm.items.items()
                        if o['epic'] != e['id'] and o['start'] and set(o['persons']) & set(it['persons'])
                        and dt.date.fromisoformat(o['start']) < b0 and dt.date.fromisoformat(o['end']) >= a1]
                busy.sort(key=lambda q: (rm.items[q]['start'], q))
                g = {'kind': 'busy', 'on': busy, 'who': ', '.join(people.get(x, x) for x in it['persons'])}
            g.update(start=a1.isoformat(), end=b0.isoformat(), next=nxt)
            out.setdefault(e['id'], []).append(g)
    return out


def gap_title(rm: Roadmap, g: dict) -> str:
    """The one-line reason shown on hover over a pause and in the «Why the pauses» list."""
    rm_items = rm.items
    d0 = dt.date.fromisoformat(g['start'])
    d1 = dt.date.fromisoformat(g['end']) - dt.timedelta(days=1)
    head = t('roadmap.gap_head', start=f'{d0:%d.%m}', end=f'{d1:%d.%m}', next=g['next'])
    if g['kind'] == 'waits':
        names = '; '.join(t('roadmap.gap_wait', id=d, title=rm_items[d]['title'], epic=rm_items[d]['epic'],
                            date=f"{dt.date.fromisoformat(rm_items[d]['end']):%d.%m}") for d in g['on'][:3])
        return head + names
    epics = list(dict.fromkeys(rm_items[q]['epic'] for q in g['on']))
    return head + t('roadmap.gap_busy', who=g['who'], epics=', '.join(epics))


def epic_edges(rm: Roadmap) -> dict[tuple[str, str], list[tuple[str, str]]]:
    """R8. Epic-level dependencies: (from epic, to epic) -> [(dependency item, dependent item)], from item deps."""
    edges: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for p, it in rm.items.items():
        for d in it['deps']:
            if d['id'] in rm.items and rm.items[d['id']]['epic'] != it['epic']:
                edges.setdefault((rm.items[d['id']]['epic'], it['epic']), []).append((d['id'], p))
    return {k: sorted(v) for k, v in sorted(edges.items())}


def deps_map_svg(rm: Roadmap) -> str:
    """R8. The dependency map on the time axis: one row per dated epic in the stage Gantt's order, its bar segments
    (pauses visible), and per pair of epics one arrow from the day the dependency item ends (row A) to the day the
    first waiting item starts (row B), so each arrow shows what a pause waits for. Thicker for more item links;
    the arrow's <title> lists every pair. Labels link to the epic pages; the page script highlights a clicked
    epic's arrows. Hrefs are root paths; write_roadmap adds the base."""
    st = rm.layout
    ep = {e['id']: e for e in rm.epics if e['start']}
    order = [eid for _, eids in st.stages for eid in sorted((x for x in eids if x in ep), key=lambda x: ep[x]['start'])]
    order += [eid for eid in sorted(ep) if eid not in order]
    W, LEFT, PAD_R, ROW_H, BAR_H = 1880, 330, 16, 24, 10
    x0 = rm.layout.axis_start
    x1 = max(rm.layout.axis_min_end, max((dt.date.fromisoformat(e['end']) for e in ep.values()), default=rm.layout.axis_start) + dt.timedelta(days=7))
    px = (W - LEFT - PAD_R) / (x1 - x0).days

    def X(d: dt.date) -> float:
        return LEFT + (d - x0).days * px

    TOP = 30
    row = {eid: TOP + i * ROW_H + ROW_H / 2 for i, eid in enumerate(order)}
    H = TOP + len(order) * ROW_H + 10
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" class="rm-deps-svg" role="img" '
           f'aria-label="{_attr(t("roadmap.deps_aria"))}">',
           '<defs><marker id="rm-dep-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
           'markerUnits="userSpaceOnUse" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" class="d-arrow" /></marker></defs>']
    tick = x0
    while tick <= x1:
        out.append(f'<line x1="{X(tick):.1f}" y1="{TOP - 6}" x2="{X(tick):.1f}" y2="{H - 10}" class="d-grid" />'
                   f'<text x="{X(tick):.1f}" y="{TOP - 12}" text-anchor="middle" class="d-tick">{tick:%d.%m}</text>')
        tick += dt.timedelta(days=14)
    for i, eid in enumerate(order):
        y = row[eid]
        if i % 2:
            out.append(f'<rect x="0" y="{y - ROW_H / 2}" width="{W}" height="{ROW_H}" class="d-band" />')
        e = ep[eid]
        out.append(f'<a href="{e["href"]}" class="d-node" data-node="{eid}"><title>{_esc(e["title"])}</title>'
                   f'<text x="{LEFT - 8}" y="{y + 4}" text-anchor="end" class="d-label">'
                   f'{_esc(eid + " " + short_epic(e["title"]))}</text></a>')
        for s0, s1, _ in epic_segments(rm, eid):
            out.append(f'<rect x="{X(s0):.1f}" y="{y - BAR_H / 2}" width="{X(s1) - X(s0):.1f}" height="{BAR_H}" rx="2" '
                       f'fill="{lane_color(e["lane"])}" class="d-bar" data-bar="{eid}" />')
    for (a, b), pairs in epic_edges(rm).items():
        if a not in row or b not in row:
            continue
        dated = [(d, q) for d, q in pairs if rm.items[d]['end'] and rm.items[q]['start']]
        if not dated:
            continue
        q0 = min(dated, key=lambda t: (rm.items[t[1]]['start'], t[1]))[1]
        d0 = max((d for d, q in dated if q == q0), key=lambda d: (rm.items[d]['end'], d))
        sx = X(dt.date.fromisoformat(rm.items[d0]['end']) + dt.timedelta(days=1)); sy = row[a]
        tx = X(dt.date.fromisoformat(rm.items[q0]['start'])); ty = row[b] + (-BAR_H / 2 if row[b] > row[a] else BAR_H / 2)
        dy = (ty - sy) * 0.5
        title = f"{a} → {b}: " + '; '.join(t('roadmap.waits', a=q, b=d) for d, q in dated[:8]) + (' …' if len(dated) > 8 else '')
        out.append(f'<path d="M {sx:.1f} {sy:.1f} C {sx:.1f} {sy + dy:.1f}, {tx:.1f} {ty - dy:.1f}, {tx:.1f} {ty:.1f}" '
                   f'class="d-edge" data-edge="{a}>{b}" stroke-width="{min(1 + len(dated) * 0.4, 3.5):.1f}" '
                   f'marker-end="url(#rm-dep-arrow)"><title>{_esc(title)}</title></path>')
    out.append('</svg>')
    return '\n'.join(out)


def law_unmatched_items(rm: Roadmap) -> list[dict]:
    """R4. For the coverage page: the law references no norm page covers -> [{'title', 'items': [{'id', 'href'}]}]
    sorted by title, each entry with the items citing it (sorted by id, linked to the item anchor)."""
    cited: dict[str, list[dict]] = {}
    for p, it in rm.items.items():
        for r in it['law']:
            if r['href'] is None:
                cited.setdefault(r['title'], []).append(
                    {'id': p, 'href': item_href(rm, it)})
    return [{'title': t, 'items': sorted(v, key=lambda x: x['id'])} for t, v in sorted(cited.items())]
