"""src/data/landscape.json — the process map on the home page: the catalog's groups, each process with its title, summary,
link and peers (the listed processes it hands work to or takes work from, from process_links — nothing drawn that the
data does not hold)."""
from __future__ import annotations

import json
import re

from bookengine.config import route, site
from bookengine.model import Book
from bookengine.texts import t
from bookengine.write import with_base_json
from bookengine.xref import process_links


def peers(book: Book) -> dict[int, set[int]]:
    out: dict[int, set[int]] = {n: set() for n in book.listed}
    for n, block in process_links(book).items():
        for l in block['out']:
            m = int(re.match(rf"{re.escape(t('notation.process'))}(\d+)", l['to']).group(1))
            if m in book.listed and m != n:
                out[n].add(m)
                out[m].add(n)
    return out


def write_landscape(book: Book) -> None:
    p = peers(book)
    groups: list[dict] = []
    for n, group, title, summary in book.catalog:
        if not groups or groups[-1]['label'] != group:
            groups.append({'label': group, 'processes': []})
        groups[-1]['processes'].append({'n': n, 'title': title, 'summary': summary,
                                        'href': f'{route("processes")}{n}/', 'peers': sorted(p.get(n, ()))})
    site().data.mkdir(parents=True, exist_ok=True)
    (site().data / 'landscape.json').write_text(json.dumps(with_base_json({'groups': groups}), ensure_ascii=False, indent=1),
                                              encoding='utf-8')
