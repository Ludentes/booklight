"""Where the borscht book's sources and outputs live, and its Site. Everything resolves from a repo root, so a test
can build a temp copy of the sample (sample_site(tmp_root)) without touching the real one."""
from __future__ import annotations

import re
from pathlib import Path

from bookengine.config import LinkRule, Site, configure, route

REPO = Path(__file__).resolve().parent.parent.parent
SCHEME_SLUGS = {'K': 'kitchen-layout', 'S': 'stove-setup'}
DEPLOY_LETTERS = ('S',)
NORM_GROUPS = ((re.compile(r'Kitchen Safety Code'), 'Kitchen Safety Code'),
               (re.compile(r'House Recipe Book'), 'House Recipe Book'))
RECIPE_CARD = re.compile(r'House Recipe Book, card (\d+)')


def _recipe_card_href(m: re.Match, errors: list[str], where: str) -> str:
    """«House Recipe Book, card N» → that norm's page (key recipe-card-N); an unknown card is an error."""
    from sample.gen.norms import all_norm_keys
    key = f'recipe-card-{m.group(1)}'
    if key not in all_norm_keys():
        errors.append(f'{where}: «{m.group(0)}» — no such card in the norms')
    return route('norms', key)


def sample_site(repo: Path = REPO) -> Site:
    from sample.gen import roadmap_style
    s = repo / 'sample'
    return Site(data=repo / 'src/data', content=repo / 'src/content/docs', public_fig=repo / 'public/fig',
                public_svg=repo / 'public/svg', base='/book', prose=s / 'prose', source_root=s / 'sources',
                scheme_slugs=SCHEME_SLUGS, deploy_letters=DEPLOY_LETTERS, render_script=repo / 'tools/render.py',
                activity_dir=s / 'sources/activity', link_rules=(LinkRule(pattern=RECIPE_CARD, href=_recipe_card_href),),
                roadmap=roadmap_style.STYLE, norm_groups=NORM_GROUPS,
                texts=repo / 'sample/prose/texts.json')


def configure_sample(repo: Path = REPO) -> None:
    configure(sample_site(repo))


def numbers(name: str) -> set[int]:
    """sample/prose/listed.txt or drafts.txt: process numbers, whitespace-separated."""
    from bookengine.config import site
    f = site().prose / name
    return {int(x) for x in f.read_text(encoding='utf-8').split()} if f.exists() else set()


def version() -> str:
    from bookengine.config import site
    return (site().source_root / 'cases/VERSION').read_text(encoding='utf-8').strip()
