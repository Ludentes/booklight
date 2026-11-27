"""The engine's texts: one keyed catalogue (i18n design 27.11, *The interface*).

bookengine/texts/en.json is the registry: a key exists only if it is there. A content project's catalogue
(Site.texts, a JSON object with an optional "locale") overrides any subset of it. Values are strings with {name}
placeholders, or plural objects of forms (en: one/other; ru: one/few/many; other locales: other).
The merged catalogue is built once per configure(); src/data/engine.json carries it to the Astro half.
"""
from __future__ import annotations

import json
import string
from pathlib import Path

from bookengine.config import site

EN = Path(__file__).resolve().parent / 'texts' / 'en.json'
# key prefixes code builds at run time (f'roadmap.risk.{code}'), which the registry test cannot see used literally
DYNAMIC_PREFIXES: tuple[str, ...] = ('test.',)

_cache: dict | None = None
_cache_site = None          # the Site object _cache and _compiled were built for
_compiled: dict = {}


def _reset() -> None:
    global _cache, _cache_site
    _cache, _cache_site = None, None
    _compiled.clear()


def _current() -> None:
    """Drop the caches when the configured Site is no longer the one they were built for."""
    global _cache_site
    from bookengine.config import site
    if _cache_site is not site():
        _reset()
        _cache_site = site()


def compiled(name: str, build):
    """build() once per Site: the regexes built from notation keys (a new Site may bring a new notation)."""
    _current()
    if name not in _compiled:
        _compiled[name] = build()
    return _compiled[name]


def words(key: str) -> tuple[str, ...]:
    """A list-valued notation key, written as one string with «|» between the items."""
    return tuple(w for w in t(key).split('|') if w)


def _registry() -> dict:
    return json.loads(EN.read_text(encoding='utf-8'))


def _fields(value) -> set[str]:
    """The placeholder names of a value (a plural object: of all its forms); a format spec or conversion is refused."""
    names = set()
    for s in (value.values() if isinstance(value, dict) else [value]):
        for _, name, spec, conv in string.Formatter().parse(s):
            if name is None:
                continue
            if spec or conv or not name.isidentifier():
                raise ValueError(f'placeholder {{{name}}} must be a plain name')
            names.add(name)
    return names


def _load() -> dict:
    texts = _registry()
    locale = 'en'
    path = site().texts
    code_keys = code_text_keys()
    if path is not None:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        locale = data.pop('locale', 'en')
        for key, value in data.items():
            if key not in texts and key in code_keys:
                if not isinstance(value, str) or _fields(value):
                    raise ValueError(f'bookengine: {path}: {key}: a code label is plain text without placeholders')
                continue
            if key not in texts:
                raise ValueError(f'bookengine: {path}: unknown text key {key}')
            if isinstance(value, dict) != isinstance(texts[key], dict):
                raise ValueError(f'bookengine: {path}: {key}: plural and plain text do not mix')
            try:
                extra = _fields(value) - _fields(texts[key])
            except ValueError as e:
                raise ValueError(f'bookengine: {path}: {key}: {e}') from None
            if extra:
                raise ValueError(f'bookengine: {path}: {key}: placeholders {sorted(extra)} are not in en.json')
        texts.update(data)
    missing = sorted(k for k in code_keys if k not in texts)
    if missing:
        raise ValueError(f'bookengine: Site.roadmap.codes name text keys no catalogue defines: {missing}')
    return {'locale': locale, 'texts': texts}


def code_text_keys() -> set[str]:
    """The text keys Site.roadmap.codes names: the content project's own vocabulary, allowed in its catalogue."""
    style = site().roadmap
    return {key for table in (style.codes if style else {}).values() for key in table.values()}


def catalogue() -> dict:
    """{'locale': str, 'texts': dict}: en.json with the site's catalogue over it."""
    global _cache
    _current()
    if _cache is None:
        _cache = _load()
    return _cache


def _format(key: str, s: str, kw: dict) -> str:
    try:
        return s.format(**kw)
    except KeyError as e:
        raise KeyError(f'bookengine: text {key}: no value for {{{e.args[0]}}}') from None


def _value(key: str):
    try:
        return catalogue()['texts'][key]
    except KeyError:
        raise KeyError(f'bookengine: no text key {key}') from None


def t(key: str, /, **kw) -> str:
    return _format(key, _value(key), kw)


def plural_form(locale: str, n: int) -> str:
    n = abs(n)   # the sign never changes the form (−5 is «many» like 5)
    if locale == 'en':
        return 'one' if n == 1 else 'other'
    if locale == 'ru':
        a, b = n % 100, n % 10
        if b == 1 and a != 11:
            return 'one'
        if 2 <= b <= 4 and not 12 <= a <= 14:
            return 'few'
        return 'many'
    return 'other'


def tn(key: str, n: int, /, **kw) -> str:
    forms = _value(key)
    form = plural_form(catalogue()['locale'], n)
    if form not in forms:
        raise KeyError(f'bookengine: text {key}: no plural form {form!r}')
    return _format(key, forms[form], {'n': n, **kw})


def missing_keys(path: Path) -> list[str]:
    """The registry keys (test.* aside) a content catalogue does not override."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return sorted(k for k in _registry() if k not in data and not k.startswith('test.'))
