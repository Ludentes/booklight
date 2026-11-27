"""Writers turn the Book into the generated site files (src/data JSON, src/content/docs .md).

Every writer registers what it wrote into a Written — the pages (path -> anchors) and every
internal href it emitted — and check_links() then verifies each href resolves to a written page
and a real anchor on it. The starlight links validator ignores the Astro process routes
(/processes/*), so the generator checks those links itself (PLAN.md, spike results).

Also the shared ASCII slug helpers: slugs and anchors are ASCII (Cyrillic is transliterated),
deterministic and unique.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from bookengine.model import Book, Case
from bookengine.texts import t

_NON_ASCII_ALNUM = re.compile(r'[^a-z0-9]+')


def slugify(text: str) -> str:
    """ASCII slug: lowercase, Site.translit applied (the content project's alphabet → Latin), non-alnum runs become
    one '-'."""
    from bookengine.config import site
    s = text.lower().translate(str.maketrans(site().translit))
    return _NON_ASCII_ALNUM.sub('-', s).strip('-')


def unique_slug(base: str, seen: set[str]) -> str:
    """Deterministic unique slug: base, base-2, base-3, ... ; base '' becomes 'item'."""
    base = base or 'item'
    slug, i = base, 2
    while slug in seen:
        slug = f'{base}-{i}'
        i += 1
    seen.add(slug)
    return slug


def norm_slugs(book: Book) -> dict[str, str]:
    """Norm key -> page slug under /normy/. Keys are ASCII today; transliteration keeps any
    Cyrillic key working. Sorted by key so the mapping is deterministic whatever the join order."""
    seen: set[str] = set()
    return {key: unique_slug(slugify(key), seen) for key in sorted(book.norms)}


def listed_cases(book: Book) -> list[Case]:
    """Cases whose feature file covers at least one listed step — only those get a Tests page."""
    files = {c.file for c in book.cases
             if any(p in book.listed for p, _ in c.steps)}
    return [c for c in book.cases if c.file in files]


def case_anchors(book: Book) -> dict[tuple[str, str], tuple[str, str]]:
    """(file, title) -> (feature_slug, scenario_anchor) for the listed cases.
    The feature slug comes from the path under acceptance/cases/; the scenario anchor from the
    title. Both ASCII and unique, so a case href always resolves (check_links proves it)."""
    features: dict[str, set[str]] = {}
    by_file: dict[str, list[Case]] = {}
    for c in listed_cases(book):
        features.setdefault(c.file, set())
        by_file.setdefault(c.file, []).append(c)
    seen_features: set[str] = set()
    feature_slug = {f: unique_slug(slugify(
        f.removeprefix('acceptance/cases/').removesuffix('.feature')), seen_features)
        for f in sorted(features)}
    out = {}
    for f, cases in by_file.items():
        seen_anchors: set[str] = set()
        for c in cases:
            out[(c.file, c.title)] = (feature_slug[f], unique_slug(slugify(c.title), seen_anchors))
    return out


def case_href(book: Book, case: Case) -> str:
    slug, anchor = case_anchors(book)[(case.file, case.title)]
    return f'{route("tests")}{slug}/#{anchor}'


@dataclass
class Written:
    pages: dict[str, set[str]] = field(default_factory=dict)   # page path -> anchors on it
    hrefs: list[str] = field(default_factory=list)             # every internal href emitted

    def page(self, path: str, *anchors: str) -> None:
        self.pages.setdefault(path, set()).update(anchors)

    def href(self, url: str) -> None:
        self.hrefs.append(url)


def check_links(book: Book, written: Written) -> None:
    """Every href the writers wrote must resolve to a written page and an anchor present on it.
    External (http/https) links are official act URLs — out of scope. Errors go to book.errors."""
    for url in written.hrefs:
        if url.startswith(('http://', 'https://')):
            continue
        path, _, frag = url.partition('#')
        if path not in written.pages:
            book.errors.append(t('write.msg.no_page', url=url, path=path))
        elif frag and frag not in written.pages[path]:
            book.errors.append(t('write.msg.no_anchor', url=url, frag=frag, path=path))


_MD_LINK = re.compile(r'\]\((/[^)\s]*)\)')


def with_base_md(text: str) -> str:
    """Prefix every site-root Markdown link with site().base. Writers and check_links work on root paths;
    the base is added only here, when a page is written."""
    from bookengine.config import route, site
    return _MD_LINK.sub(lambda m: f']({site().base}{m.group(1)})', text)


def with_base_json(obj):
    """Prefix every site-root 'href'/'link' value with site().base, recursively."""
    from bookengine.config import site
    if isinstance(obj, dict):
        return {k: (site().base + v if k in ('href', 'link') and isinstance(v, str) and v.startswith('/') else with_base_json(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [with_base_json(x) for x in obj]
    return obj
