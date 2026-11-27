"""Task 10. Write src/data/processes/<n>.json for the listed processes and src/data/sidebar.json —
the only inputs of the process pages.

JSON shape (src/components/ProcessPage.astro reads exactly this; gen/sample.py produces a valid example):

{ "n": 3, "title": str, "intro": str (plain text paragraphs, \\n\\n-separated), "scenario": str | null,
  "actors": {alias: name}, "demo_sha": str,
  "steps": [ { "id": "p3-18", "label": "P3:18", "n": 18, "frm": name, "to": name, "text": str,
               "prose": str (plain text paragraphs), "marks": [Mark], "notes": [str],
               "norms": [{"key", "title", "meaning", "slug"}], "basis": [marker],
               "cases": [{"title", "href"}], "wip_cases": [{"title", "href"}],
               "screens": [str], "excerpt_svg": str } ],
  "links_in":  [{"from": "P9:4", "href": "/processes/9/#p9-4", "to": "p3-18"}],
  "links_out": [{"from": "p3-18", "to": "P9:4", "href": "/processes/9/#p9-4"}],
  "panel": {"title": str, "items": [str]},
  "views": [view] (gen/write/views.py: sequence — message line and label carry data-step; activity — each step box is
           <a href="#p3-18" data-step="p3-18">; then one mermaid or image view per figure under the diagram),
  "figures": {"title": str, "lead": str, "items": [{"alt", "href", "pack", "note", "width", "view", "sections"}],
              "tables"} | null,   (sections: the commentary per ref line, gen/write/figure_sections.py)
  "figures_before": {"title", "lead", "lead_html", "href"} | null }  (the source's pointer line before the diagram,
           naming a scheme: shown above the steps as a card linking the scheme page; design 2026-11-13)
  Each step also carries "prose_html": [str] — its prose as paragraphs with process and scheme references («P…», «I:…») linked (xref.link_refs).
             (the source's figures under the diagram, e.g. a reserves figure: copied byte for byte to public/fig/, `pack` is
             the source path a dist check can compare against)

All strings are plain text except *_svg / svg, which are already-escaped SVG markup, and *_html.

Only processes in book.listed are written. `svgs` is dict[int, dict[str, str]] keyed by process
number, each with 'sequence' and 'map' holding already-tagged inline SVG (Task 7 builds them in
parallel; build.py wires the real ones later) — a missing entry writes "". A link to an unlisted
process has "href": null and renders as plain text (no dead links). @wip cases are not coverage:
they sit in "wip_cases" (shown as coverage.unbuilt, «not built yet») and never count on the coverage page. Everything
written is registered into `written` for check_links().
"""
from __future__ import annotations

import json
from html import escape
import re
import shutil
from pathlib import Path

from bookengine.config import route, site
from bookengine.excerpt import excerpt
from bookengine.model import Book, FigureBlock, Scheme, covered_by, step_id, step_label
from bookengine.prose import load_figure_prose, load_intro, load_prose
from bookengine.svg import svg_width
from bookengine.texts import t, words
from bookengine.write import Written, case_anchors, norm_slugs, with_base_json
from bookengine.write.figure_sections import fig_letter, figure_sections
from bookengine.write.views import process_views, view_id
from bookengine.xref import link_refs, process_links

CODE = re.compile(r'`([^`]+)`')
BOLD = re.compile(r'\*\*([^*]+)\*\*')


def inline_html(s: str) -> str:
    """The source's inline Markdown in a figure note or table (code, bold) as safe HTML; everything else escaped."""
    return BOLD.sub(r'<strong>\1</strong>', CODE.sub(r'<code>\1</code>', escape(s, quote=False)))


def write_process_json(book: Book, svgs: dict[int, dict[str, str]],
                       written: Written | None = None,
                       handoffs_path: 'Path | None' = None, *, schemes: dict[str, Scheme],
                       figures: dict[int, FigureBlock], pointers: dict[int, tuple[str, str]],
                       panels: dict[int, tuple[str, list[str]]]) -> Written:
    """The process pages' JSON and the sidebars. The content project reads the sources and passes them in:
    the figure blocks and scheme pointers per process, the schemes, and each listed process's map panel."""
    written = written or Written()
    slugs = norm_slugs(book)
    anchors = case_anchors(book)
    links = process_links(book, handoffs_path)
    (site().data / 'processes').mkdir(parents=True, exist_ok=True)
    keys = {l: {k for ks in sc.refs.values() for k in ks} for l, sc in schemes.items()}
    step_counts = {m: len(p.steps) for m, p in book.processes.items()}

    def linked(text: str, where: str) -> list[str]:
        hrefs: list[str] = []
        out = [link_refs(t, set(book.listed), step_counts, keys, book.errors, where, hrefs)
               for t in re.split(r'\n\n+', text or '') if t.strip()]
        for h in hrefs:
            written.href(h)
        return out

    shutil.rmtree(site().public_fig, ignore_errors=True)
    sidebar: list[dict[str, str]] = []
    for n in sorted(book.listed):
        proc = book.processes[n]
        prose = load_prose(n)
        panel_title, panel_items = panels[n]
        page = f'{route("processes")}{n}/'
        steps = []
        for s in proc.steps:
            covering = covered_by(book.cases, n, s.n)
            wip = [c for c in book.cases if (n, s.n) in c.steps and c.wip]
            screens: list[str] = []
            for c in covering:
                for scr in c.screens:
                    if scr not in screens:
                        screens.append(scr)
            steps.append({
                'id': step_id(n, s.n),
                'label': step_label(n, s.n),
                'n': s.n,
                'frm': proc.actors.get(s.frm, s.frm),
                'to': proc.actors.get(s.to, s.to),
                'text': s.text,
                'prose': prose.get(s.n, ''),
                'marks': sorted(s.marks),
                'notes': list(s.notes),
                'norms': [{'key': k, 'title': book.norms[k].title, 'meaning': book.norms[k].meaning,
                           'slug': slugs[k]} for k in s.norms if k in book.norms],
                'basis': list(s.basis),
                'cases': [{'title': c.title, 'href': f'{route("tests")}{anchors[(c.file, c.title)][0]}/'
                                                     f'#{anchors[(c.file, c.title)][1]}'}
                          for c in covering if (c.file, c.title) in anchors],
                'wip_cases': [{'title': c.title, 'href': f'{route("tests")}{anchors[(c.file, c.title)][0]}/'
                                                         f'#{anchors[(c.file, c.title)][1]}'}
                              for c in wip if (c.file, c.title) in anchors],
                'screens': screens,
                'excerpt_svg': excerpt(proc, s.n),
                'prose_html': linked(prose.get(s.n, ''), step_label(n, s.n)),
            })
        data = {
            'n': n,
            'draft': n not in book.strict,
            'title': proc.title,
            'intro': load_intro(n) or '',
            'scenario': proc.scenario,
            'actors': proc.actors,
            'demo_sha': book.demo_sha,
            'steps': steps,
            'links_in': links[n]['in'],
            'links_out': links[n]['out'],
            'panel': {'title': panel_title, 'items': list(panel_items),
                      'items_html': [(linked(x, t('process.panel_where', n=n)) or [''])[0] for x in panel_items]},
            'views': process_views(n, svgs.get(n, {}), figures[n].figures if n in figures else []),
            'figures': _figures(figures.get(n), load_figure_prose(n), linked),
            'figures_before': _pointer(pointers.get(n), linked),
        }
        (site().data / 'processes' / f'{n}.json').write_text(
            json.dumps(with_base_json(data), ensure_ascii=False, indent=1), encoding='utf-8')
        written.page(page, *(step_id(n, s.n) for s in proc.steps),
                     *(x['id'] for it in (data['figures'] or {}).get('items', []) for x in it['sections']))
        for block in (data['links_in'], data['links_out']):
            for l in block:
                if l['href']:
                    written.href(l['href'])
        draft = f" {t('process.draft')}" if n not in book.strict else ''
        sidebar.append({'label': f"{t('notation.process')}{n}. {proc.title}" + draft, 'link': page})
        written.href(page)
    if book.catalog:   # grouped the way the client reads (prose/processes.tsv), in its order
        by_link = {s['link']: s for s in sidebar}
        grouped: list[dict] = []
        for n, group, _, _ in book.catalog:
            if not grouped or grouped[-1]['label'] != group:
                grouped.append({'label': group, 'items': []})
            grouped[-1]['items'].append(by_link[f'{route("processes")}{n}/'])
        sidebar = grouped
    (site().data / 'sidebar.json').write_text(
        json.dumps(sidebar, ensure_ascii=False), encoding='utf-8')
    # the scheme pages (design 2026-11-13) — after the processes: PUBLIC_FIG was reset above
    from bookengine.prose import load_scheme_prose
    from bookengine.write.scheme_json import write_scheme_json
    items = write_scheme_json(book, schemes, {l: load_scheme_prose(l) for l in schemes}, written)
    deploy = [f'{route("schemes")}{site().scheme_slugs[l]}/' for l in site().deploy_letters]
    (site().data / 'schemes-sidebar.json').write_text(json.dumps([i for i in items if i['link'] not in deploy], ensure_ascii=False), encoding='utf-8')
    (site().data / 'deploy-sidebar.json').write_text(json.dumps([i for i in items if i['link'] in deploy], ensure_ascii=False), encoding='utf-8')
    for it in items:
        written.href(it['link'])
    return written


def _figures(block, texts: dict | None = None, linked=None) -> dict | None:
    """Copy one process's figures to public/fig/ unchanged and describe them for the page."""
    if block is None:
        return None
    items = []
    for f in block.figures:   # the file itself is copied by its view (views.figure_view)
        width = svg_width(f.src) if f.src.suffix == '.svg' else None
        items.append({'alt': f.alt, 'href': f'/fig/{f.name}', 'pack': str(f.src.relative_to(site().source_root)),
                      'note': inline_html(f.note) if f.note else None, 'width': width, 'view': view_id(f),
                      'sections': figure_sections(f, (texts or {}).get(fig_letter(f), {}),
                                                  linked or (lambda t, w: [t]))})
    # the source puts the figures under its diagram and opens with notation.diagram_above («The diagram above — …»); in the book the diagram sits in the
    # side pane and the figures come after the steps, so that one pointer sentence is dropped, the rest kept as written
    lead = re.sub(rf"^{re.escape(t('notation.diagram_above'))}[^.]*\.\s*", '', block.lead)
    # note, table lead and cells carry the source's inline Markdown (`O`, **bold**): sent as HTML, shown with set:html
    tables = [{'title': tb.title, 'lead': inline_html(tb.lead), 'header': [inline_html(h) for h in tb.header],
               'rows': [[inline_html(c) for c in r] for r in tb.rows]} for tb in block.tables]
    return {'title': block.title, 'lead': lead, 'items': items, 'tables': tables}


def _pointer(ptr: tuple[str, str] | None, linked) -> dict | None:
    """The source's pointer line before a process diagram: its lead with references linked, and the scheme page it names."""
    if ptr is None:
        return None
    title, lead = ptr
    letters = ''.join(sorted(set(site().scheme_slugs) - set(site().deploy_letters)))
    pointer = '|'.join(map(re.escape, words('notation.scheme_pointer')))
    m = re.search(rf'(?:{pointer}) ([{re.escape(letters)}])', lead) if letters else None
    html = linked(lead, title)
    return {'title': title, 'lead': lead, 'lead_html': html[0] if html else '',
            'href': f'{route("schemes")}{site().scheme_slugs[m.group(1)]}/' if m else None}
