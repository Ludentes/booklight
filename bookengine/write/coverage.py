"""Task 10. Tests and Coverage: the tester's pages.

testy/<feature-slug>.md, one per feature file that covers at least one listed step: each scenario's
title and Gherkin text as text, an <a id> anchor per scenario (Markdown can't make an ASCII
anchor), links back to the steps it covers. «not built yet» marks a @wip scenario; a wip case
is never coverage.

pokrytie.md: per listed step its case count and links, the steps no case covers (wip-only steps
named as «not built yet»), the norms the sources hold no saved copy of (notation.not_verified in
norms_lib's meaning), the generator's warnings, and (R4) the law references the roadmap cites
that have no norm page yet.
"""
from __future__ import annotations

from bookengine.config import route, site
from bookengine.model import Book, covered_by, step_id, step_label
from bookengine.texts import t, tn
from bookengine.write import Written, case_anchors, listed_cases, norm_slugs, with_base_md


def roadmap_norms_md(unmatched: list[dict], written: Written) -> str:
    """R4. The coverage page's «Roadmap norms without a page in the book» section: each unmatched
    law title (sorted) with the items citing it as links to the item anchors. One sentence when none.
    Root paths: with_base_md adds the base when the page is written."""
    out = f"\n## {t('coverage.roadmap_norms')}\n\n"
    if not unmatched:
        return out + t('coverage.roadmap_norms_none') + '\n'
    out += t('coverage.roadmap_norms_lead') + '\n'
    for e in unmatched:
        out += f"\n- {e['title']} — " + ', '.join(
            f"[{i['id']}]({i['href']})" for i in e['items']) + '\n'
        for i in e['items']:
            written.href(i['href'])
    return out


def _frontmatter(title: str, description: str | None = None) -> str:
    fm = f'---\ntitle: {title}\n'
    if description:
        fm += f'description: {description}\n'
    return fm + '---\n\n'


def _step_link(book: Book, p: int, k: int) -> str:
    """Link to a listed step, plain «Pp:k» text when the process isn't in the book yet."""
    label = step_label(p, k)
    return f'[{label}]({route("processes")}{p}/#{step_id(p, k)})' if p in book.listed else label


def write_cases(book: Book, written: Written | None = None) -> Written:
    written = written or Written()
    anchors = case_anchors(book)
    directory = site().content / site().routes.tests
    directory.mkdir(parents=True, exist_ok=True)
    by_file: dict[str, list] = {}
    for c in listed_cases(book):
        by_file.setdefault(c.file, []).append(c)
    index_entries = []
    for f in sorted(by_file):
        cases = by_file[f]
        slug = anchors[(cases[0].file, cases[0].title)][0]
        page = f'{route("tests")}{slug}/'
        rel = f.removeprefix('acceptance/cases/').removesuffix('.feature')
        body = _frontmatter(rel, t('coverage.cases_description'))
        body += t('coverage.cases_file', file=f, sha=book.demo_sha) + '\n'
        page_anchors = []
        for c in cases:
            _slug, anchor = anchors[(c.file, c.title)]
            page_anchors.append(anchor)
            title = c.title + (f" — {t('coverage.unbuilt')}" if c.wip else '')
            body += f'\n<a id="{anchor}"></a>\n\n## {title}\n\n'
            steps = ', '.join(_step_link(book, p, k) for p, k in c.steps) or t('coverage.no_steps')
            body += t('coverage.steps', steps=steps) + '\n\n'
            if c.screens:
                body += t('coverage.screens', screens=', '.join(f'`{s}`' for s in c.screens)) + '\n\n'
            body += '```gherkin\n' + c.text + '\n```\n'
            for p, k in c.steps:
                if p in book.listed:
                    written.href(f'{route("processes")}{p}/#{step_id(p, k)}')
        (directory / f'{slug}.md').write_text(with_base_md(body), encoding='utf-8')
        written.page(page, *page_anchors)
        n_steps = len({(p, k) for c in cases for p, k in c.steps if p in book.listed})
        index_entries.append(f'- [{rel}]({page}) — ' + tn('coverage.book_steps', n_steps))
        written.href(page)
    index = _frontmatter(t('coverage.tests_title'), t('coverage.tests_description'))
    index += t('coverage.tests_lead') + '\n\n'
    index += '\n'.join(index_entries) + '\n'
    (directory / 'index.md').write_text(with_base_md(index), encoding='utf-8')
    written.page(route('tests'))
    written.href(route('tests'))
    return written


def write_coverage(book: Book, written: Written | None = None,
                   roadmap_law: list[dict] | None = None) -> Written:
    """roadmap_law (R4): roadmap.law_unmatched_items(rm) — the section appended at the end; without
    it the page is exactly as before (existing callers and tests)."""
    written = written or Written()
    anchors = case_anchors(book)
    slugs = norm_slugs(book)
    body = _frontmatter(t('coverage.title'), t('coverage.description'))
    body += t('coverage.lead') + '\n'
    uncovered: list[tuple[int, int]] = []
    unbuilt: list[str] = []
    for n in sorted(book.listed):
        proc = book.processes[n]
        body += f"\n## {t('notation.process')}{n}. {proc.title}\n\n"
        for s in proc.steps:
            covering = covered_by(book.cases, n, s.n)
            wip = [c for c in book.cases if (n, s.n) in c.steps and c.wip]
            written.href(f'{route("processes")}{n}/#{step_id(n, s.n)}')
            if covering:
                titles = ', '.join(
                    f'[{c.title}]({route("tests")}{anchors[(c.file, c.title)][0]}/'
                    f'#{anchors[(c.file, c.title)][1]})' for c in covering)
                body += f'- {step_label(n, s.n)} — {len(covering)}: {titles}\n'
                for c in covering:
                    written.href(f'{route("tests")}{anchors[(c.file, c.title)][0]}/'
                                 f'#{anchors[(c.file, c.title)][1]}')
            elif wip:
                body += f"- {step_label(n, s.n)} — {t('coverage.unbuilt')}\n"
                unbuilt.append(step_label(n, s.n))
            else:
                body += f"- {step_label(n, s.n)} — {t('coverage.no_test')}\n"
                uncovered.append((n, s.n))
    body += f"\n## {t('coverage.uncovered')}\n\n"
    body += ('\n'.join(f'- [{step_label(p, k)}]({route("processes")}{p}/#{step_id(p, k)})' for p, k in uncovered)
             or t('coverage.all_covered')) + '\n'
    if unbuilt:
        body += f"\n## {t('coverage.unbuilt_heading')}\n\n"
        body += '\n'.join(f"- {u} — {t('coverage.unbuilt_wip')}" for u in unbuilt) + '\n'
    not_verified = [key for key, norm in sorted(book.norms.items())
                    if t('notation.not_verified') in norm.meaning]
    body += f"\n## {t('coverage.not_verified')}\n\n"
    body += ('\n'.join(f'- [{book.norms[key].title}]({route("norms")}{slugs[key]}/)' for key in not_verified)
             or t('coverage.all_verified')) + '\n'
    for key in not_verified:
        written.href(f'{route("norms")}{slugs[key]}/')
    if book.warnings:
        body += f"\n## {t('coverage.warnings')}\n\n"
        body += '\n'.join(f'- {w}' for w in book.warnings) + '\n'
    if roadmap_law is not None:
        body += roadmap_norms_md(roadmap_law, written)
    (site().content / f'{site().routes.coverage}.md').write_text(with_base_md(body), encoding='utf-8')
    written.page(route('coverage'))
    written.href(route('coverage'))
    return written
