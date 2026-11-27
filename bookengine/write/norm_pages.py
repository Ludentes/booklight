"""Task 10. Norms: one Starlight page per norm (title, meaning, official URL, citing steps) and
normy/index.md grouped by act. Citations come from listed steps only — an unlisted process has no
page, so linking to it would be a dead link. Freshness fields (edition date, saved copy) are shown
when norms_lib carries them; today's norms_lib doesn't, so nothing is rendered for them.
"""
from __future__ import annotations

import re

from bookengine.config import route, site
from bookengine.model import Book, step_id, step_label
from bookengine.texts import t
from bookengine.write import Written, norm_slugs, with_base_md



def act_of(title: str) -> str:
    """The act of a citation: the first Site.norm_groups rule that matches, else the last whitespace token."""
    for pat, fmt in site().norm_groups:
        m = pat.search(title)
        if m:
            return fmt.format(*m.groups()) if '{}' in fmt else fmt
    return title.split()[-1].strip(').,;»')


def _frontmatter(title: str, description: str | None = None) -> str:
    fm = f'---\ntitle: {title}\n'
    if description:
        fm += f'description: {description}\n'
    return fm + '---\n\n'


def write_norm_pages(book: Book, written: Written | None = None) -> Written:
    written = written or Written()
    slugs = norm_slugs(book)
    directory = site().content / site().routes.norms
    directory.mkdir(parents=True, exist_ok=True)
    by_act: dict[str, list[str]] = {}
    for key in sorted(book.norms, key=lambda k: book.norms[k].title):
        norm = book.norms[key]
        cited = [(p, k) for p, k in norm.steps if p in book.listed]
        slug = slugs[key]
        body = _frontmatter(norm.title) + norm.meaning + '\n\n'
        freshness = [f for f in (getattr(norm, 'edition', None), getattr(norm, 'saved', None)) if f]
        if freshness:
            body += t('norm_pages.freshness', dates='; '.join(freshness)) + '\n\n'
        body += f"[{t('norm_pages.official')}]({norm.url})\n"
        if cited:
            body += f"\n## {t('norm_pages.citing_steps')}\n\n"
            for p, k in sorted(cited):
                href = f'{route("processes")}{p}/#{step_id(p, k)}'
                body += f'- [{step_label(p, k)}]({href})\n'
                written.href(href)
        else:
            body += '\n' + t('norm_pages.not_cited') + '\n'
        (directory / f'{slug}.md').write_text(with_base_md(body), encoding='utf-8')
        written.page(f'{route("norms")}{slug}/')
        by_act.setdefault(act_of(norm.title), []).append(
            f'- [{norm.title}]({route("norms")}{slug}/)')
        written.href(f'{route("norms")}{slug}/')
    index = _frontmatter(t('norm_pages.title'), t('norm_pages.description'))
    index += t('norm_pages.lead') + '\n'
    for act in sorted(by_act):
        index += f'\n## {act}\n\n' + '\n'.join(sorted(by_act[act])) + '\n'
    (directory / 'index.md').write_text(with_base_md(index), encoding='utf-8')
    written.page(route('norms'))
    written.href(route('norms'))
    return written
