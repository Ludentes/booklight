"""The sign-in parts of the built sample (auth plan, Task 4): the bare invite page shows nothing of the book, and every
book page carries the hidden sign-in status. Marker «sample»: it runs the generator and astro build."""
import re
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
pytestmark = pytest.mark.sample


@pytest.fixture(scope='module')
def dist():
    gen = subprocess.run([sys.executable, '-I', str(ROOT / 'build.py')], cwd=ROOT, capture_output=True, text=True,
                         encoding='utf-8', timeout=900)
    assert gen.returncode == 0, gen.stdout[-3000:] + gen.stderr[-3000:]
    build = subprocess.run(['pnpm', 'exec', 'astro', 'build'], cwd=ROOT, capture_output=True, text=True,
                           encoding='utf-8', timeout=900)
    assert build.returncode == 0, build.stdout[-3000:] + build.stderr[-3000:]
    return ROOT / 'dist'


def test_invite_page_is_bare(dist):
    page = (dist / 'invite-needed/index.html').read_text(encoding='utf-8')
    assert 'You need an invite' in page and 'Ask the person who sent you here' in page
    assert '<html lang="en">' in page
    assert '<nav' not in page and '/_astro/' not in page and '<script' not in page
    assert 'Cooking the borscht' not in page and 'borscht' not in page.lower()


def test_book_pages_carry_the_hidden_status(dist):
    for rel in ('index.html', 'processes/3/index.html'):
        page = (dist / rel).read_text(encoding='utf-8')
        m = re.search(r'<span class="bl-auth(?: [^"]*)?"( hidden)?', page)   # Astro adds its scoped class
        assert m and m.group(1), rel
        assert '/book/_auth/me' in page, rel


def test_comment_anchors(dist):
    """comments updates plan, Task 1: the build prints each step section and writes the anchor map."""
    import re
    m = json.loads((dist / 'comment-anchors.json').read_text())
    assert m['version'] == 1 and m['moves'] == []
    k = m['pages']['schemes/kitchen-layout']['k-pass']
    assert re.fullmatch(r'[0-9a-f]{12}', k['fp']) and re.fullmatch(r'[0-9a-f]{12}', k['lp'])
    assert 'p3-1' in m['pages']['processes/3']
    html = (dist / 'schemes/kitchen-layout/index.html').read_text()
    tag = re.search(r'<section[^>]*data-step="k-pass"[^>]*>', html).group(0)
    assert f'data-fp="{k["fp"]}"' in tag and f'data-lp="{k["lp"]}"' in tag
