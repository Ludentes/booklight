"""i18n Task 4c: the roadmap's texts come from the catalogue, and catalogue text is escaped in the SVG."""
import json
from dataclasses import replace

import pytest

from bookengine import config
from bookengine.roadmap import check_model, deps_map_svg, gantt_svg, people_gantt_svg
from conftest import marked_catalogue
from roadmap_fixture import make, style


@pytest.fixture
def site_with(tmp_path):
    original = config.site()

    def use(path):
        config.configure(replace(original, roadmap=style(), texts=path))
    yield use
    config.configure(original)


def test_texts_escaped_in_svg(site_with, tmp_path):
    f = tmp_path / 'c.json'
    f.write_text(json.dumps({'roadmap.reserve_label': 'A <&> "B" · {sp}', 'roadmap.gantt_aria': 'X "Y" <Z>'}),
                 encoding='utf-8')
    site_with(f)
    svg = gantt_svg(make())
    assert '>A &lt;&amp;&gt; "B" · ' in svg and 'A <&>' not in svg          # text content
    assert 'aria-label="X &quot;Y&quot; &lt;Z&gt;"' in svg                   # an attribute


def test_roadmap_texts_from_catalogue(site_with, tmp_path):
    site_with(marked_catalogue(tmp_path))
    rm = make()
    rm.epics[1]['items'].append('P-001')
    check_model(rm)
    assert rm.errors and all(e.startswith('⟦roadmap.msg.') for e in rm.errors)
    svgs = gantt_svg(make()) + people_gantt_svg(make()) + deps_map_svg(make())
    for key in ('roadmap.reserve', 'roadmap.milestones', 'roadmap.outside', 'roadmap.gantt_aria',
                'roadmap.people_aria', 'roadmap.deps_aria'):
        assert f'⟦{key}⟧' in svgs, key
