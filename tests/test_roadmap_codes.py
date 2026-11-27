"""The roadmap's vocabulary is the content project's (Site.roadmap.codes): its roles, risk sources, owners and extra
flags, each code naming a text key its own catalogue defines. The engine ships none of them."""
import json
from dataclasses import replace

import pytest

from bookengine import config, texts
from bookengine.config import RoadmapStyle

STYLE = RoadmapStyle(lane_colors={'A': '#000'}, lane_labels={'A': 'a'}, people_order=('P',), outside_arrow='→',
                     flags=('⚠', 'by client'),
                     codes={'role': {'COOK': 'kitchen.role_cook'}, 'owner': {'us': 'kitchen.owner_us',
                                                                              'supplier': 'kitchen.owner_supplier'}})


def _with(tmp_path, catalogue: dict, style=STYLE):
    f = tmp_path / 'texts.json'
    f.write_text(json.dumps(catalogue), encoding='utf-8')
    return replace(config.site(), texts=f, roadmap=style)


def test_engine_ships_no_project_vocabulary():
    reg = json.loads((texts.EN).read_text(encoding='utf-8'))
    for key in reg:
        assert not key.startswith(('roadmap.role_', 'roadmap.risk_source_', 'roadmap.owner_')), key
    flags = sorted(k for k in reg if k.startswith('roadmap.flag_'))
    assert flags == ['roadmap.flag_blocked', 'roadmap.flag_by_client', 'roadmap.flag_critical', 'roadmap.flag_cut'], flags   # generic only


def test_catalogue_may_define_the_keys_its_codes_name(tmp_path):
    original = config.site()
    config.configure(_with(tmp_path, {'kitchen.role_cook': 'cook', 'kitchen.owner_us': 'ours',
                                      'kitchen.owner_supplier': "the supplier's"}))
    try:
        assert texts.t('kitchen.role_cook') == 'cook'
    finally:
        config.configure(original)


def test_a_code_key_no_catalogue_defines_is_an_error(tmp_path):
    original = config.site()
    try:
        with pytest.raises(ValueError, match=r'codes.*kitchen\.owner_supplier'):
            config.configure(_with(tmp_path, {'kitchen.role_cook': 'cook', 'kitchen.owner_us': 'ours'}))
            texts.catalogue()
    finally:
        config.configure(original)


def test_a_key_no_code_names_is_still_unknown(tmp_path):
    original = config.site()
    try:
        with pytest.raises(ValueError, match=r'unknown text key kitchen\.role_chef'):
            config.configure(_with(tmp_path, {'kitchen.role_cook': 'cook', 'kitchen.owner_us': 'ours',
                                              'kitchen.owner_supplier': 's', 'kitchen.role_chef': 'chef'}))
            texts.catalogue()
    finally:
        config.configure(original)


def test_engine_json_carries_the_codes(tmp_path):
    from bookengine.write.engine_json import write_engine_json
    original = config.site()
    config.configure(replace(_with(tmp_path, {'kitchen.role_cook': 'cook', 'kitchen.owner_us': 'ours',
                                              'kitchen.owner_supplier': 's'}), data=tmp_path / 'data'))
    try:
        write_engine_json()
        codes = json.loads((tmp_path / 'data/engine.json').read_text(encoding='utf-8'))['codes']
    finally:
        config.configure(original)
    assert codes['role'] == {'COOK': 'kitchen.role_cook'} and list(codes['owner']) == ['us', 'supplier']
    assert codes['flag_order'] == ['⚠', 'by client']


def test_segment_owner_is_the_common_owner_else_the_first():
    from bookengine.roadmap import segment_owner
    owners = {'us': 'k1', 'supplier': 'k2'}
    assert segment_owner([{'owner': 'supplier'}, {'owner': 'supplier'}], owners) == 'supplier'
    assert segment_owner([{'owner': 'supplier'}, {'owner': 'us'}], owners) == 'us'
    assert segment_owner([{'owner': 'us'}], {}) == 'us'
