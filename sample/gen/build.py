"""The borscht book's pipeline: read every source → join → check → write. `load_book()` stops before writing (the
readers' tests use it); `main()` reads and checks every source first and writes nothing if
any of them fails, then clears what an earlier build wrote and writes the whole book.

  python -I build.py                 the book
  python -I build.py --strict-text   the gate: a scheme or figure element with no text is an error
"""
from __future__ import annotations

import sys

from bookengine.config import site


def load_book():
    """(book, extra): the joined, checked book and what the writers need besides it."""
    from bookengine.catalog import apply_catalog, load_catalog
    from bookengine.model import check, join
    from bookengine.prose import (check_figure_prose, check_prose, check_scheme_prose, load_figure_prose, load_prose,
                                  load_scheme_prose)
    from bookengine.write.figure_sections import fig_letter, figure_refs
    from sample.gen.figures import parse_figures, section_text
    from sample.gen.schemes import parse_pointers, parse_schemes
    from sample.gen import paths
    from sample.gen.cases import load_cases
    from sample.gen.maps import load_map
    from sample.gen.norms import load_norms
    from sample.gen.seq import parse_processes, scenario_for

    src = site().source_root / 'processes.md'
    processes = parse_processes(src)
    for n, proc in processes.items():
        proc.scenario = scenario_for(src, n)
    maps = {n: load_map(n) for n in processes}
    norms = load_norms()
    listed, drafts = paths.numbers('listed.txt'), paths.numbers('drafts.txt')
    book = join(processes, maps, norms, load_cases(), listed | drafts, paths.version(), strict=listed)
    apply_catalog(book, load_catalog())
    check(book, maps, norms)
    check_prose(book, {n: load_prose(n) for n in book.processes})
    schemes = parse_schemes(src)
    check_scheme_prose(book, schemes, {letter: load_scheme_prose(letter) for letter in schemes})
    figures = parse_figures(src)
    figs = {n: {fig_letter(f): figure_refs(f) for f in b.figures if figure_refs(f)[0]} for n, b in figures.items()}
    figs = {n: v for n, v in figs.items() if v}
    check_figure_prose(book, figs, {n: load_figure_prose(n) for n in figs}, {n: section_text(src, n) for n in figs})
    extra = {'maps': maps, 'schemes': schemes, 'figures': figures, 'pointers': parse_pointers(src),
             'panels': {n: maps[n].panel for n in sorted(book.listed)}}
    return book, extra


def clear_generated() -> None:
    """Remove what an earlier build wrote, so a page dropped from the sources never survives into dist."""
    import shutil
    s = site()
    for d in (s.data, s.public_fig, s.public_svg):
        shutil.rmtree(d, ignore_errors=True)
    if s.content.is_dir():
        for p in s.content.iterdir():
            if p.name != 'index.md':
                shutil.rmtree(p) if p.is_dir() else p.unlink()


def main(argv: list[str]) -> int:
    from bookengine import roadmap as roadmap_model
    from bookengine.diagrams import render_svgs
    from bookengine.prose import strict_text
    from bookengine.write import Written, check_links, norm_slugs
    from bookengine.write import coverage, glossary, landscape, norm_pages, overview, process_json
    from bookengine.write.engine_json import write_engine_json
    from bookengine.write.roadmap import write_roadmap
    from sample.gen.glossary import load_glossary
    from sample.gen.roadmap import load_roadmap

    # read and check everything first: a source that fails stops the build before anything is cleared or written
    try:
        book, extra = load_book()
        rm = load_roadmap(norm_slugs={book.norms[k].title: slug for k, slug in norm_slugs(book).items()})
        entries = load_glossary()
    except ValueError as e:
        print('ERROR', e)
        print('1 errors, 0 warnings (nothing written)')
        return 1
    roadmap_model.check_model(rm)
    book.errors += rm.errors
    if book.errors:
        for e in book.errors:
            print('ERROR', e)
        print(f'{len(book.errors)} errors, {len(book.warnings)} warnings (nothing written)')
        return 1

    clear_generated()
    write_engine_json()
    written = Written()
    process_json.write_process_json(book, render_svgs(book), written,
                                    schemes=extra['schemes'], figures=extra['figures'], pointers=extra['pointers'],
                                    panels=extra['panels'])
    norm_pages.write_norm_pages(book, written)
    write_roadmap(rm, written)
    coverage.write_cases(book, written)
    coverage.write_coverage(book, written, roadmap_model.law_unmatched_items(rm))
    glossary.write_glossary(book, entries, written)
    overview.write_overview(book, written)
    landscape.write_landscape(book)
    check_links(book, written)
    if '--strict-text' in argv:
        strict_text(book)
    for e in book.errors:
        print('ERROR', e)
    for w in (book.warnings if '--verbose' in argv else []):
        print('WARNING', w)
    print(f'{len(book.errors)} errors, {len(book.warnings)} warnings')
    return 1 if book.errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
