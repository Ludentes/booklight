"""src/data/engine.json: the merged text catalogue and the routes, for the Astro half (i18n design 27.11)."""
from __future__ import annotations

import json
from dataclasses import asdict

from bookengine.config import site
from bookengine.texts import catalogue


def write_engine_json() -> None:
    style = site().roadmap
    codes = {**(style.codes if style else {}),
             'flag_order': [f for f in (style.flags if style else ()) if not f.startswith('✂')]}
    data = {**catalogue(), 'routes': asdict(site().routes), 'codes': codes}
    site().data.mkdir(parents=True, exist_ok=True)
    (site().data / 'engine.json').write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
