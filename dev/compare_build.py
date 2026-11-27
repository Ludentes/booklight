"""Compare two build output trees (generator output or dist) as the same build.

  python3 dev/compare_build.py A B [--allow GLOB]... [--strip-attr NAME]...
      one line per difference, then «N differences»; exit 0 only when N = 0
      --allow: a normalised path (fnmatch glob) whose difference is expected and checked elsewhere
      --strip-attr: an HTML attribute removed from both sides before comparing (i18n: data-alt-label)

Normalised before comparing (spec: *Proving identity*):
- draw.io's random export id  ge-svg-<20 chars>  → ge-svg-X;
- Astro chunk names  _astro/<name>.<hash>.<ext>  → _astro/<hash>.<ext>, in paths and in text; files pair by hash;
- Astro scope hashes  astro-<8>  (and data-astro-cid-<8>): paired by order of appearance in each file. The pairing must
  be one-to-one across the whole tree, or it counts as a difference.
- a chunk whose hash changed but whose name didn't (one file of that name and extension only in A, one only in B) is
  paired with its namesake, and A's references to the old hash read as the new one: a moved component gets a new scope
  class, which rehashes its CSS chunk. The pair's content is still compared, scope classes one-to-one as above.
Skipped: pagefind/ — Starlight's search index, compressed and hashed from the pages, which are compared themselves.
"""
from __future__ import annotations

import fnmatch
import re
import sys
from pathlib import Path

DRAWIO_ID = re.compile(r'ge-svg-[A-Za-z0-9_-]{20}')
CHUNK = re.compile(r'_astro/[^/"\'\s()]*?\.([A-Za-z0-9_-]{8})\.([a-z0-9]+)\b')
SCOPE = re.compile(r'(?<=astro-)(?:cid-)?([a-z0-9]{8})\b')


def _chunk(s: str) -> str:
    return CHUNK.sub(r'_astro/\1.\2', s)


SKIP = ('pagefind/',)


def _files(root: Path) -> tuple[dict[str, Path], list[str]]:
    """Files by normalised path, and the normalised paths two files share (chunks with one hash and extension):
    those can't be paired, so they count as differences instead of one file hiding the other."""
    out: dict[str, Path] = {}
    clash: list[str] = []
    for p in sorted(root.rglob('*')):
        if p.is_file() and not (r := p.relative_to(root).as_posix()).startswith(SKIP):
            k = _chunk(r)
            if k in out:
                clash.append(k)
            out[k] = p
    return out, clash


def _text(p: Path) -> str | None:
    try:
        return p.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        return None


NAMED_CHUNK = re.compile(r'^_astro/(?:.*/)?([^/]*?)\.([A-Za-z0-9_-]{8})\.([a-z0-9]+)$')


def _rehashed(fa: dict[str, Path], fb: dict[str, Path], ra: Path, rb: Path) -> dict[str, str]:
    """Old hash → new hash for chunks present once on each side under one name and extension, with different hashes."""
    def unpaired(files, other, root):
        groups: dict[tuple, list] = {}
        for k in files.keys() - other.keys():
            m = NAMED_CHUNK.match(files[k].relative_to(root).as_posix())
            if m:
                groups.setdefault((m.group(1), m.group(3)), []).append(m.group(2))
        return groups
    ga, gb = unpaired(fa, fb, ra), unpaired(fb, fa, rb)
    return {ga[n][0]: gb[n][0] for n in ga.keys() & gb.keys() if len(ga[n]) == 1 and len(gb[n]) == 1}


def compare(a: Path, b: Path, allow: tuple = (), strip: tuple = ()) -> list[str]:
    (fa, ca), (fb, cb) = _files(a), _files(b)
    rehash = _rehashed(fa, fb, a, b)
    fa = {re.sub(r'(?<=_astro/)([A-Za-z0-9_-]{8})(?=\.)', lambda m: rehash.get(m.group(1), m.group(1)), k): p
          for k, p in fa.items()}
    diffs = [f'two files share one normalised name in A: {k}' for k in sorted(set(ca))]
    diffs += [f'two files share one normalised name in B: {k}' for k in sorted(set(cb))]
    diffs += [f'only in A: {k}' for k in sorted(fa.keys() - fb.keys())]
    diffs += [f'only in B: {k}' for k in sorted(fb.keys() - fa.keys())]
    fwd: dict[str, str] = {}
    back: dict[str, str] = {}
    for k in sorted(fa.keys() & fb.keys()):
        ta, tb = _text(fa[k]), _text(fb[k])
        if ta is None or tb is None:
            if fa[k].read_bytes() != fb[k].read_bytes():
                diffs.append(f'differs: {k}')
            continue
        ta, tb = DRAWIO_ID.sub('ge-svg-X', _chunk(ta)), DRAWIO_ID.sub('ge-svg-X', _chunk(tb))
        for name in strip:
            attr = re.compile(rf' {re.escape(name)}="[^"]*"')
            ta, tb = attr.sub('', ta), attr.sub('', tb)
        if rehash:
            ta = re.sub(r'(?<=_astro/)([A-Za-z0-9_-]{8})(?=\.)', lambda m: rehash.get(m.group(1), m.group(1)), ta)
        ha, hb = SCOPE.findall(ta), SCOPE.findall(tb)
        if len(ha) != len(hb):
            diffs.append(f'differs: {k}')
            continue
        clash = False
        for x, y in zip(ha, hb):
            if fwd.setdefault(x, y) != y or back.setdefault(y, x) != x:
                clash = True
        if clash:
            diffs.append(f'scope classes not one-to-one: {k}')
            continue
        if SCOPE.sub(lambda m: m.group(0).replace(m.group(1), fwd[m.group(1)]), ta) != tb:
            diffs.append(f'differs: {k}')
    return [d for d in diffs if not any(fnmatch.fnmatch(d.split(': ', 1)[1], g) for g in allow)]


def main(argv: list[str]) -> int:
    paths, allow, strip = [], [], []
    it = iter(argv)
    for arg in it:
        if arg == '--allow':
            allow.append(next(it))
        elif arg == '--strip-attr':
            strip.append(next(it))
        else:
            paths.append(arg)
    if len(paths) != 2:
        print(__doc__)
        return 2
    d = compare(Path(paths[0]), Path(paths[1]), tuple(allow), tuple(strip))
    for line in d:
        print(line)
    print(f'{len(d)} differences')
    return 0 if not d else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
