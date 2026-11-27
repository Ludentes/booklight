"""Scheme pages (design 2026-11-13): src/data/schemes/<slug>.json for each «Scheme <letter>» section of the source.

{ "letter": "I", "slug": "identification", "title": str, "lead": str, "page": "/schemes/identification/",
  "views": [view] (gen/write/views.py; the map first, its referenced nodes tagged),
  "sections": [{"id": "i-f-a2", "label": "I:F-A2", "key": "F-A2", "node": "PA2", "node_label": str,
                "prose": str, "prose_html": [str], "figures_view": str | null}],
  "figures": [{"view", "alt", "note", "href"}]  (the cards in the text column: every figure but the map),
  "tables": [...] }

Sections come in ref-line order. A section's `figures_view` is the first non-map figure whose alt or note names its
label («I:F-A2», whole: «I:F-A» does not match it): the card scheme.open_steps in that section switches the pane to it.
"""
from __future__ import annotations

import json
import re

from bookengine.config import route, site
from bookengine.model import Book, ref_anchor, ref_label
from bookengine.model import Scheme
from bookengine.texts import t
from bookengine.write import Written, with_base_json
from bookengine.write.process_json import inline_html
from bookengine.write.views import figure_view, view_id
from bookengine.xref import apply_link_rules_html, link_refs


def scheme_page(s: Scheme) -> str:
    return f'{route("schemes")}{s.slug}/'


def scheme_keys(schemes: dict[str, Scheme]) -> dict[str, set[str]]:
    return {l: {k for keys in s.refs.values() for k in keys} for l, s in schemes.items()}


def paragraphs_html(text: str, book: Book, schemes: dict[str, Scheme], where: str, written: Written) -> list[str]:
    steps = {n: len(p.steps) for n, p in book.processes.items()}
    hrefs: list[str] = []
    out = [link_refs(p, set(book.listed), steps, scheme_keys(schemes), book.errors, where, hrefs)
           for p in (text or '').split('\n\n') if p.strip()]
    for h in hrefs:
        written.href(h)
    return out


def write_scheme_json(book: Book, schemes: dict[str, Scheme], texts: dict[str, dict[str, str]],
                      written: Written) -> list[dict]:
    (site().data / 'schemes').mkdir(parents=True, exist_ok=True)
    items = []
    for letter, s in schemes.items():
        page = scheme_page(s)
        prefix = f'v-{s.slug}'
        hrefs: list[str] = []

        def h(x: str, where: str = t('scheme.where', letter=letter)) -> str:
            return apply_link_rules_html(inline_html(x), book.errors, where, hrefs)
        views, cards = [], []
        for i, f in enumerate(s.figures):
            if i == s.map_index:
                views.insert(0, figure_view(f, prefix, vid='map', refs=s.refs, letter=letter))
            else:
                views.append(figure_view(f, prefix))
                cards.append({'view': view_id(f), 'alt': f.alt, 'note': h(f.note) if f.note else None,
                              'href': f'/fig/{f.name}'})
        sections = []
        for node, keys in s.refs.items():
            for key in keys:
                label = ref_label(letter, key)
                prose = texts.get(letter, {}).get(key, '')
                names = re.compile(re.escape(label) + r'(?![^\W_]|-)')   # «I:F-A» is not «I:F-A2»
                fig = next((c['view'] for c in cards if names.search(c['alt']) or names.search(c['note'] or '')), None)
                sections.append({'id': ref_anchor(letter, key), 'label': label, 'key': key, 'node': node,
                                 'node_label': s.labels.get(node, ''), 'prose': prose,
                                 'prose_html': paragraphs_html(prose, book, schemes, label, written),
                                 'figures_view': fig})
        tables = [{'title': tb.title, 'lead': h(tb.lead), 'header': [h(x) for x in tb.header],
                   'rows': [[h(c) for c in r] for r in tb.rows]} for tb in s.tables]
        lead_html = [h(s.lead)] if s.lead else []   # the lead explains key notation («I:F-…»): only the content project's document references are linked
        for x in hrefs:
            written.href(x)
        data = {'letter': letter, 'slug': s.slug, 'title': s.title, 'lead': s.lead, 'page': page,
                'lead_html': lead_html[0] if lead_html else '',
                'views': views, 'sections': sections, 'figures': cards, 'tables': tables}
        (site().data / 'schemes' / f'{s.slug}.json').write_text(
            json.dumps(with_base_json(data), ensure_ascii=False, indent=1), encoding='utf-8')
        written.page(page, *(x['id'] for x in sections))
        items.append({'label': t('scheme.sidebar', letter=letter, title=s.title), 'link': page})
    return items
