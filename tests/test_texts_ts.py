"""site/texts.ts agrees with bookengine.texts on plurals and placeholders; integration.mjs takes its routes from
src/data/engine.json (i18n design 27.11, *Generated data*)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bookengine import texts

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which('node')


def _fn(src: str, name: str) -> str:
    m = re.search(rf'export const {name} = .*?\n\}};', src, re.S)
    assert m, f'{name} not found in site/texts-core.ts'
    return m.group(0).replace('export const', 'const')


def test_plural_and_fmt_agree():
    assert NODE, 'node is required: the site kit builds with it'
    src = (ROOT / 'site/texts-core.ts').read_text(encoding='utf-8')
    values = [(loc, n) for loc in ('ru', 'en', 'de') for n in (0, 1, 2, 5, 11, 12, 21, 22, 25, 111, 112, -1, -5, -22)]
    probe = _fn(src, 'pluralForm') + '\n' + _fn(src, 'fmt') + '\nconsole.log(JSON.stringify([' + \
        repr([list(v) for v in values]) + '.map(([l, n]) => pluralForm(l, n)), fmt("a {x} b {y}", {x: 1, y: "z"}), fmt("a {{b}} {x}", {x: 1})]));\n'
    out = subprocess.run([NODE, '-e', probe], capture_output=True, text=True, check=True)
    forms, formatted, braces = json.loads(out.stdout.strip().splitlines()[-1])
    assert forms == [texts.plural_form(loc, n) for loc, n in values]
    assert formatted == 'a 1 b z'
    assert braces == 'a {{b}} {x}'.format(x=1) == 'a {b} 1'


PROBE = '''
import bookEngine from %s;
const routes = [];
const hook = bookEngine().hooks['astro:config:setup'];
try {
  hook({ config: { root: new URL(%s) }, injectRoute: (r) => routes.push(r.pattern), updateConfig: () => {} });
  console.log(JSON.stringify(routes));
} catch (e) { console.log(JSON.stringify({ error: e.message })); }
'''


def _run(root: Path):
    js = PROBE % (json.dumps((ROOT / 'site/integration.mjs').as_uri()), json.dumps(root.as_uri() + '/'))
    out = subprocess.run([NODE, '--input-type=module', '-e', js], capture_output=True, text=True, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_integration_reads_routes(tmp_path):
    assert NODE
    (tmp_path / 'src/data').mkdir(parents=True)
    (tmp_path / 'src/data/engine.json').write_text(json.dumps(
        {'locale': 'ru', 'texts': {}, 'routes': {'processes': 'processes', 'schemes': 'skhemy'}}), encoding='utf-8')
    assert _run(tmp_path) == ['/processes/[n]', '/skhemy/[slug]', '/invite-needed/index.html']


def test_integration_without_engine_json(tmp_path):
    assert NODE
    assert _run(tmp_path) == {'error': 'book-engine: src/data/engine.json missing — run the generator first'}
