"""bookengine.config: one Site the content project configures; link rules; the engine imports no content project."""
import ast
import re
from dataclasses import replace
from pathlib import Path

import pytest

from bookengine import config

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def keep_site(monkeypatch):
    monkeypatch.setattr(config, '_site', config._site)


def test_site_unconfigured(keep_site, monkeypatch):
    monkeypatch.setattr(config, '_site', None)
    with pytest.raises(RuntimeError, match=r'bookengine: configure\(Site\(\.\.\.\)\) was not called'):
        config.site()


def test_configure_then_site(keep_site):
    s = replace(config.site(), base='/x')
    config.configure(s)
    assert config.site() is s


def _link(text):
    from bookengine.xref import link_refs
    errors, hrefs = [], []
    return link_refs(text, set(), {}, {}, errors, 'test', hrefs), errors, hrefs


def test_link_rule_applies(keep_site):
    rule = config.LinkRule(pattern=re.compile('EXAMPLE'), href=lambda m, errors, where: '/x/')
    config.configure(replace(config.site(), link_rules=(rule,)))
    html, errors, hrefs = _link('see EXAMPLE')
    assert '<a href="/book/x/">EXAMPLE</a>' in html and hrefs == ['/x/'] and errors == []


def test_link_rule_in_escaped_html(keep_site):
    from bookengine.xref import apply_link_rules_html
    rule = config.LinkRule(pattern=re.compile('EXAMPLE'), href=lambda m, errors, where: '/x/')
    config.configure(replace(config.site(), link_rules=(rule,)))
    hrefs = []
    out = apply_link_rules_html('EXAMPLE <a href="/y/">EXAMPLE</a>', [], 'test', hrefs)
    assert out == '<a href="/book/x/">EXAMPLE</a> <a href="/y/">EXAMPLE</a>' and hrefs == ['/x/']


def test_no_rules_links_nothing_extra(keep_site):
    config.configure(replace(config.site(), link_rules=()))
    html, _, hrefs = _link('see document 50, open question 3')
    assert '<a' not in html and hrefs == []


def test_engine_imports_no_content_project():
    bad = {}
    for p in (ROOT / 'bookengine').rglob('*.py'):
        mods = set()
        for node in ast.walk(ast.parse(p.read_text(encoding='utf-8'))):
            if isinstance(node, ast.Import):
                mods |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods |= {node.module}
        hit = sorted(m for m in mods if m == 'gen' or m.startswith('gen.'))
        if hit:
            bad[p.relative_to(ROOT).as_posix()] = hit
    assert bad == {}


def test_roadmap_style_unset(keep_site):
    config.configure(replace(config.site(), roadmap=None))
    with pytest.raises(RuntimeError) as e:
        config.roadmap_style()
    assert str(e.value) == 'bookengine: Site.roadmap is not set'


def test_roadmap_style_set(keep_site):
    style = config.RoadmapStyle(lane_colors={'A': '#000'}, lane_labels={'A': 'Lane A'}, people_order=('X',),
                                outside_arrow='→', flags=('⚠',))
    config.configure(replace(config.site(), roadmap=style))
    assert config.roadmap_style().lane_colors['A'] == '#000'


def test_unit_site_is_not_sample():
    """Unit tests run on their own Site (tests/unit_site.py), never on the sample book's folders."""
    from pathlib import Path
    from bookengine.config import site
    root = Path(__file__).resolve().parent.parent
    assert 'sample' not in str(site().prose)
    assert site().data != root / 'src/data'
