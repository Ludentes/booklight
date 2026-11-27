"""bookengine.texts: the catalogue, its overrides, plurals, routes and engine.json (i18n design 27.11, *The interface*).
Cyrillic test input is written with \\u escapes: the engine's files hold no Cyrillic (test_no_cyrillic)."""
import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from bookengine import config, texts
from bookengine.config import Routes

ROOT = Path(__file__).resolve().parent.parent
PRIVET = '\u041f\u0440\u0438\u0432\u0435\u0442'   # Russian «hello»


@pytest.fixture(autouse=True)
def keep_site(monkeypatch):
    monkeypatch.setattr(config, '_site', config._site)
    yield
    texts._reset()


def _site_with(tmp_path, data: dict | None, **kw):
    path = None
    if data is not None:
        path = tmp_path / 'texts.json'
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    config.configure(replace(config.site(), data=tmp_path, texts=path, **kw))
    return path


def test_t_default(tmp_path):
    _site_with(tmp_path, None)
    assert texts.t('test.hello', name='A') == 'Hello, A'
    assert texts.catalogue()['locale'] == 'en'


def test_override(tmp_path):
    _site_with(tmp_path, {'locale': 'ru', 'test.hello': PRIVET + ', {name}'})
    assert texts.t('test.hello', name='A') == PRIVET + ', A'
    assert texts.catalogue()['locale'] == 'ru'


def test_unknown_key_in_code(tmp_path):
    _site_with(tmp_path, None)
    with pytest.raises(KeyError, match='no text key test.nope'):
        texts.t('test.nope')


def test_unknown_key_in_catalogue(tmp_path):
    with pytest.raises(ValueError, match=r'texts\.json: unknown text key test\.nope'):
        _site_with(tmp_path, {'test.nope': 'x'})


def test_override_unknown_placeholder(tmp_path):
    with pytest.raises(ValueError, match='who'):
        _site_with(tmp_path, {'test.hello': 'Hi {who}'})


def test_override_format_spec_refused(tmp_path):
    with pytest.raises(ValueError, match='name'):
        _site_with(tmp_path, {'test.hello': 'Hi {name:>5}'})


def test_missing_placeholder_names_key(tmp_path):
    _site_with(tmp_path, None)
    with pytest.raises(KeyError, match=r'test\.hello.*name'):
        texts.t('test.hello')


@pytest.mark.parametrize('locale,n,form', [
    ('ru', 0, 'many'), ('ru', 1, 'one'), ('ru', 2, 'few'), ('ru', 5, 'many'), ('ru', 11, 'many'), ('ru', 12, 'many'),
    ('ru', 21, 'one'), ('ru', 22, 'few'), ('ru', 25, 'many'), ('ru', 111, 'many'), ('ru', 112, 'many'),
    ('en', 0, 'other'), ('en', 1, 'one'), ('en', 2, 'other'), ('de', 1, 'other')])
def test_plural_forms(locale, n, form):
    assert texts.plural_form(locale, n) == form


def test_tn_en(tmp_path):
    _site_with(tmp_path, None)
    assert texts.tn('test.items', 1) == '1 item' and texts.tn('test.items', 0) == '0 items'


def test_tn_ru(tmp_path):
    shtuka, shtuki, shtuk = '\u0448\u0442\u0443\u043a\u0430', '\u0448\u0442\u0443\u043a\u0438', '\u0448\u0442\u0443\u043a'   # Russian «piece»: one, few, many
    _site_with(tmp_path, {'locale': 'ru', 'test.items': {'one': '{n} ' + shtuka, 'few': '{n} ' + shtuki,
                                                         'many': '{n} ' + shtuk}})
    assert texts.tn('test.items', 21) == '21 ' + shtuka
    assert texts.tn('test.items', 12) == '12 ' + shtuk
    assert texts.tn('test.items', 3) == '3 ' + shtuki


def test_missing_keys(tmp_path):
    path = _site_with(tmp_path, {'locale': 'ru'})
    registry = json.loads((ROOT / 'bookengine/texts/en.json').read_text(encoding='utf-8'))
    expected = sorted(k for k in registry if not k.startswith('test.'))
    assert texts.missing_keys(path) == expected


def test_routes_validated(tmp_path):
    with pytest.raises(ValueError, match='a/b'):
        _site_with(tmp_path, None, routes=Routes(schemes='a/b'))


def test_routes_defaults():
    r = Routes()
    assert (r.processes, r.schemes, r.norms, r.tests, r.coverage, r.overview, r.glossary, r.roadmap,
            r.roadmap_links, r.roadmap_milestones) == ('processes', 'schemes', 'norms', 'tests', 'coverage',
                                                       'overview', 'glossary', 'roadmap', 'links', 'milestones')


def test_engine_json(tmp_path):
    _site_with(tmp_path, {'locale': 'ru', 'test.hello': PRIVET + ', {name}'}, routes=Routes(schemes='skhemy'))
    from bookengine.write.engine_json import write_engine_json
    write_engine_json()
    data = json.loads((tmp_path / 'engine.json').read_text(encoding='utf-8'))
    assert data['locale'] == 'ru'
    assert data['texts']['test.hello'] == PRIVET + ', {name}' and data['texts']['test.items']['one'] == '{n} item'
    assert data['routes']['schemes'] == 'skhemy' and data['routes']['processes'] == 'processes'


KEY_USE = re.compile(r'''\b(?:tn?|words)\(\s*['"]([a-z][a-z0-9_.]*)['"]''')


def test_registry_complete():
    registry = json.loads((ROOT / 'bookengine/texts/en.json').read_text(encoding='utf-8'))
    used = set()
    for pattern in ('bookengine/**/*.py', 'site/**/*.astro', 'site/**/*.ts'):
        for f in ROOT.glob(pattern):
            used |= set(KEY_USE.findall(f.read_text(encoding='utf-8')))
    assert sorted(used - registry.keys()) == [], 'keys used in code but missing from en.json'
    dead = [k for k in registry if k not in used and not k.startswith(texts.DYNAMIC_PREFIXES)]
    assert dead == [], 'keys in en.json no code uses'


def test_catalogue_follows_site_restore(tmp_path, monkeypatch):
    """Restoring config._site (as monkeypatch does) must not leave another Site's catalogue or regexes cached."""
    import json
    from dataclasses import replace
    from bookengine import config, texts
    original = config.site()
    f = tmp_path / 'c.json'
    f.write_text(json.dumps({'test.hello': 'Hi {name}'}), encoding='utf-8')
    config.configure(replace(original, texts=f))
    assert texts.t('test.hello', name='x') == 'Hi x'
    monkeypatch.setattr(config, '_site', original)
    assert texts.t('test.hello', name='x') == 'Hello, x'
    assert texts.compiled('probe', lambda: original) is original


def test_placeholder_may_be_named_key():
    """t()/tn()'s own parameters are positional-only, so a text may use {key} or {n} as a placeholder name."""
    from bookengine.texts import t
    assert t('model.msg.box_norm', n=1, box='b', key='k') == 'p1: box «b»: unknown norm «k»'


def test_english_defaults_are_neutral():
    """The English defaults carry no content project's domain: neutral basis markers, and the roadmap's unit is SP
    (story points)."""
    en = json.loads((ROOT / 'bookengine/texts/en.json').read_text(encoding='utf-8'))
    flat = json.dumps(en).lower()
    assert 'depositor' not in flat and 'parrot' not in flat
    assert en['roadmap.pop'] == {'one': '{n} SP', 'other': '{n} SP'}


def test_plural_negative():
    """The sign doesn't change the form (Python's % would give −1 % 10 == 9 in ru)."""
    from bookengine.texts import plural_form
    assert plural_form('ru', -1) == 'one' and plural_form('ru', -5) == 'many' and plural_form('ru', -22) == 'few'
    assert plural_form('en', -1) == 'one'


def test_english_values_name_no_project():
    """The English defaults name no project: no «demo», «pack» or «2027» in any value."""
    en = json.loads((ROOT / 'bookengine/texts/en.json').read_text(encoding='utf-8'))
    vals = [v for x in en.values() for v in (x.values() if isinstance(x, dict) else [x]) if isinstance(v, str)]
    hits = sorted(v for v in vals if any(w in v.lower() for w in ('demo', 'pack', '2027', "client's lawyer")))
    assert hits == []
