"""The two copies of the roadmap's number forms agree: bookengine.roadmap.pop/two_numbers and
site/components/roadmap-format.ts's formatter(T).pop/twoNumbers, on the engine's English and on a Russian catalogue
(moved from docs' test_roadmap_r5.py, design 27.11; i18n Task 5)."""
import json
import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from bookengine import config, texts
from bookengine.roadmap import pop, two_numbers

ROOT = Path(__file__).resolve().parent.parent
RU = {'locale': 'ru',
      'roadmap.pop': {'one': '{n} \u043f\u043e\u043f\u0443\u0433\u0430\u0439', 'few': '{n} \u043f\u043e\u043f\u0443\u0433\u0430\u044f', 'many': '{n} \u043f\u043e\u043f\u0443\u0433\u0430\u0435\u0432'},
      'roadmap.two_numbers': '{own} + {by_client} by-client-ru'}
VALUES = [(0, 0), (1, 0), (8, 47), (21, 3), (112, 0), (0, 13), (22, 1), (5, 20), (11, 2)]


def _fn(path: str, name: str) -> str:
    src = (ROOT / path).read_text(encoding='utf-8')
    m = re.search(rf'export const {name} = .*?\n\}};', src, re.S)
    assert m, f'{name} not found in {path}'
    return m.group(0).replace('export const', 'const')


@pytest.mark.parametrize('catalogue', [None, RU], ids=['en', 'ru'])
def test_two_numbers_matches_ts(catalogue, tmp_path):
    node = shutil.which('node')
    assert node, 'node is required: the site kit builds with it'
    original = config.site()
    if catalogue:
        f = tmp_path / 'ru.json'
        f.write_text(json.dumps(catalogue, ensure_ascii=False), encoding='utf-8')
        config.configure(replace(original, texts=f))
    try:
        T = texts.catalogue()
        expected = [two_numbers(a, b) for a, b in VALUES] + [pop(a) for a, _ in VALUES]
    finally:
        config.configure(original)
    js = '\n'.join([_fn('site/texts-core.ts', 'pluralForm'), _fn('site/texts-core.ts', 'fmt'),
                    _fn('site/components/roadmap-format.ts', 'formatter')])
    probe = js + f'\nconst F = formatter({json.dumps(T, ensure_ascii=False)});\n' + \
        'console.log(JSON.stringify(' + json.dumps([list(v) for v in VALUES]) + \
        '.map(([a, b]) => F.twoNumbers(a, b)).concat(' + json.dumps([list(v) for v in VALUES]) + \
        '.map(([a]) => F.pop(a)))));\n'
    out = subprocess.run([node, '-e', probe], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout.strip().splitlines()[-1]) == expected
    if catalogue:
        assert expected[1] == '1 \u043f\u043e\u043f\u0443\u0433\u0430\u0439' and expected[2] == '8 \u043f\u043e\u043f\u0443\u0433\u0430\u0435\u0432 + 47 by-client-ru'
    else:
        assert expected[1] == '1 SP' and expected[2] == '8 SP + 47 by client choice'


def test_codes_listed_in_order():
    """A page that explains every label (docs' «how to read» page) walks formatter(T).codes: the generic risk levels,
    then the content project's own tables (Site.roadmap.codes) in their order; an engine with no codes lists none."""
    js = '\n'.join([_fn('site/texts-core.ts', 'pluralForm'), _fn('site/texts-core.ts', 'fmt'),
                    _fn('site/components/roadmap-format.ts', 'formatter')])
    T = {**texts.catalogue(), 'codes': {'risk_source': {'HEAT': 'k.heat', 'SUPPLY': 'k.supply'},
                                        'flag': {'⚠': 'k.warn'}, 'flag_order': ['⚠', 'by client', 'blocked']}}
    T['texts'] = {**T['texts'], 'k.heat': 'the cold room', 'k.supply': 'the market', 'k.warn': 'needs the inspector'}
    probe = js + f'\nconst F = formatter({json.dumps(T)});\nconst E = formatter({json.dumps(texts.catalogue())});\n' + \
        'console.log(JSON.stringify([F.codes.risk, F.codes.riskSource, F.codes.flags, F.codes.flags.map((f) => F.flagLabel(f)),' \
        ' F.riskSource("HEAT+SUPPLY+ODD"), E.codes.riskSource, E.riskSource("OFFER"), E.flagLabel("⚠")]));\n'
    out = subprocess.run([shutil.which('node'), '-e', probe], capture_output=True, text=True, check=True)
    risk, sources, flags, labels, joined, bare, raw, raw_flag = json.loads(out.stdout.strip().splitlines()[-1])
    assert risk == ['H', 'M', 'L']
    assert sources == ['HEAT', 'SUPPLY'] and joined == 'the cold room, the market, ODD'
    assert flags == ['⚠', 'by client', 'blocked']
    assert labels == ['needs the inspector', 'by client', 'waits for an outside decision']
    assert bare == [] and raw == 'OFFER' and raw_flag == '⚠'   # no codes: the code itself, never another project's word


def test_formatter_builds_from_a_subset():
    """A client script builds formatter(T) from only the keys its payload carries (RoadmapOverview); building it
    must read no key, so a key the script never uses cannot break the panel (found by docs' test_roadmap_panel)."""
    js = '\n'.join([_fn('site/texts-core.ts', 'pluralForm'), _fn('site/texts-core.ts', 'fmt'),
                    _fn('site/components/roadmap-format.ts', 'formatter')])
    T = {'locale': 'en', 'texts': {'roadmap.pop': {'one': '{n} SP', 'other': '{n} SP'}}}
    probe = js + f'\nconst F = formatter({json.dumps(T)});\nconsole.log(JSON.stringify(F.pop(2)));\n'
    out = subprocess.run([shutil.which('node'), '-e', probe], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-500:]
    assert json.loads(out.stdout.strip().splitlines()[-1]) == '2 SP'
