"""The borscht book end to end: build.py --strict-text renders the diagrams and writes every kind of page
(borscht plan, Task 6). Marker «sample»: it renders (mermaid-cli, draw.io), so `pnpm run test` skips it and
`pnpm run test:sample` runs it."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
pytestmark = pytest.mark.sample
STEP_KEYS = {'id', 'label', 'n', 'frm', 'to', 'text', 'prose', 'marks', 'notes', 'norms', 'basis', 'cases', 'wip_cases',
             'screens', 'excerpt_svg', 'prose_html'}   # the process page's step contract (docs gen/tests/test_write.py)


@pytest.fixture(scope='module')
def built():
    stale = ROOT / 'src/content/docs/stale.md'
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_text('# stale\n', encoding='utf-8')
    r = subprocess.run([sys.executable, '-I', str(ROOT / 'build.py'), '--strict-text'], cwd=ROOT,
                       capture_output=True, text=True, encoding='utf-8', timeout=900)
    return r


def test_strict_build_clean(built):
    assert built.returncode == 0, built.stdout[-3000:] + built.stderr[-3000:]
    assert built.stdout.strip().splitlines()[-1] == '0 errors, 4 warnings'


def test_build_clears_stale_page(built):
    assert not (ROOT / 'src/content/docs/stale.md').exists()


def test_pages_by_kind(built):
    data, docs = ROOT / 'src/data', ROOT / 'src/content/docs'
    assert sorted(p.name for p in (data / 'processes').glob('*.json')) == ['1.json', '2.json', '3.json', '4.json']
    assert json.loads((data / 'processes/4.json').read_text())['draft'] is True
    assert {p.name for p in (data / 'schemes').glob('*.json')} == {'kitchen-layout.json', 'stove-setup.json'}
    norms = (docs / 'norms/index.md').read_text()
    assert 'Kitchen Safety Code' in norms and 'House Recipe Book' in norms
    assert (docs / 'norms/recipe-card-4.md').exists()
    assert list((docs / 'tests').glob('*.md'))
    coverage = (docs / 'coverage.md').read_text()
    assert 'Not built in the implementation yet' in coverage and 'Kitchen Safety Code, section 9' in coverage
    assert 'Zazharka' in (docs / 'glossary.md').read_text()
    ov = (docs / 'overview.md').read_text()
    assert ov.count('#p3-7') == 1 and 'the pot goes to the hall' in ov
    assert (data / 'landscape.json').exists()
    rm = data / 'roadmap'
    assert {p.name for p in rm.glob('*.json')} == {'index.json', 'vehi.json', 'e01.json', 'e02.json', 'e03.json',
                                                   'e04.json', 'e05.json'}
    assert (ROOT / 'public/fig').is_dir() and list((ROOT / 'public/fig').iterdir())


def test_step_keys(built):
    for f in (ROOT / 'src/data/processes').glob('*.json'):
        for s in json.loads(f.read_text())['steps']:
            assert set(s) == STEP_KEYS, (f.name, s['id'])
