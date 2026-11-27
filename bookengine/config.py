"""The engine's paths and conventions, set once per build by the content project (engine design 26.11, *Python*).

Engine modules read them with site() at call time, never at import, so a test or another content project can configure
its own Site. Docs configures its Site in gen/paths.py.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class LinkRule:
    """An extra prose link the content project adds: text matching `pattern` links to href(match, errors, where).
    href may append an error naming `where` (a dead target) and still return a page to link."""
    pattern: re.Pattern
    href: Callable[[re.Match, list, str], str]


@dataclass(frozen=True)
class RoadmapStyle:
    """The roadmap's presentation conventions (bookengine.roadmap reads them with roadmap_style())."""
    lane_colors: dict       # lane code → bar colour
    lane_labels: dict       # lane code → legend label
    people_order: tuple     # person ids, the people Gantt's rows in order
    outside_arrow: str      # the text on the outside step's arrow in the stage Gantt
    flags: tuple            # the item flags the drill-down panel knows, in order
    # the content project's vocabulary: {'role' | 'risk_source' | 'owner' | 'flag': {code: text key}}. Each key is one
    # its own catalogue defines (en.json has none); an unlisted code is shown as written. The first owner is «ours».
    codes: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Routes:
    """The URL slugs of the engine's pages; the roadmap's sub-pages nest under `roadmap`."""
    processes: str = 'processes'
    schemes: str = 'schemes'
    norms: str = 'norms'
    tests: str = 'tests'
    coverage: str = 'coverage'
    overview: str = 'overview'
    glossary: str = 'glossary'
    roadmap: str = 'roadmap'
    roadmap_links: str = 'links'
    roadmap_milestones: str = 'milestones'


@dataclass(frozen=True)
class Site:
    data: Path              # generated JSON (src/data)
    content: Path           # generated pages (src/content/docs)
    public_fig: Path        # copied figures, served at /fig/
    public_svg: Path
    base: str               # the site's base path, e.g. '/book'
    prose: Path             # hand-written prose: d<n>.md, intro/, scheme and figure prose, processes.tsv
    source_root: Path       # what a figure's source path (`pack`) is relative to
    scheme_slugs: dict      # scheme letter → page slug
    deploy_letters: tuple   # letters shown under the deployment group instead of the other diagrams
    render_script: Path     # the Mermaid render script (render.py svg <dir>)
    activity_dir: Path      # the activity-map specs d<n>_spec.py and gen_drawio.py
    link_rules: tuple = ()  # extra prose links (LinkRule)
    roadmap: RoadmapStyle | None = None   # the roadmap's conventions; None: the content project has no roadmap
    texts: Path | None = None   # the content project's text catalogue (bookengine.texts); None: English only
    routes: Routes = Routes()   # page slugs
    norm_groups: tuple = ()     # (pattern, label_format) pairs grouping norm pages by act
    translit: dict = field(default_factory=dict)       # character → Latin, applied by slugify()
    scheme_prose: dict = field(default_factory=dict)   # scheme letter → prose file; default scheme-<letter>.md


_site: Site | None = None


def configure(site_: Site) -> None:
    """Set the Site, then check its routes and text catalogue (a bad one raises ValueError here, not mid-build)."""
    global _site
    for name, slug in asdict(site_.routes).items():
        if not slug or '/' in slug:
            raise ValueError(f'bookengine: Site.routes.{name} = {slug!r}: a slug, without «/»')
    _site = site_
    from bookengine import texts
    texts._reset()
    texts.catalogue()


def site() -> Site:
    if _site is None:
        raise RuntimeError('bookengine: configure(Site(...)) was not called')
    return _site


def route(name: str, *rest) -> str:
    """A page's site-root path from Site.routes: route('norms', 'x') → '/norms/x/'. The roadmap's sub-pages nest
    under it: route('roadmap_links') → '/roadmap/links/'."""
    r = site().routes
    parts = [r.roadmap, getattr(r, name)] if name.startswith('roadmap_') else [getattr(r, name)]
    return '/' + '/'.join([*parts, *map(str, rest)]) + '/'


def roadmap_style() -> RoadmapStyle:
    style = site().roadmap
    if style is None:
        raise RuntimeError('bookengine: Site.roadmap is not set')
    return style
