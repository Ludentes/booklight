"""compare_build: two output trees are the same build once draw.io ids, Astro scope classes and chunk names are normalised."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location('compare_build', Path(__file__).resolve().parent.parent / 'dev' / 'compare_build.py')
cb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cb)


def tree(root: Path, files: dict[str, str | bytes]) -> Path:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body if isinstance(body, bytes) else body.encode('utf-8'))
    return root


def test_identical_trees_pass(tmp_path):
    a = tree(tmp_path / 'a', {'x.html': '<p>x</p>', 'img.png': b'\x89PNG'})
    b = tree(tmp_path / 'b', {'x.html': '<p>x</p>', 'img.png': b'\x89PNG'})
    assert cb.compare(a, b) == []


def test_drawio_id_only_passes(tmp_path):
    a = tree(tmp_path / 'a', {'p.json': '{"svg": "<svg id=\\"ge-svg-AAAAAAAAAAAAAAAAAAAA\\"> #ge-svg-AAAAAAAAAAAAAAAAAAAA"}'})
    b = tree(tmp_path / 'b', {'p.json': '{"svg": "<svg id=\\"ge-svg-B-_BBBBBBBBBBBBBBBBB\\"> #ge-svg-B-_BBBBBBBBBBBBBBBBB"}'})
    assert cb.compare(a, b) == []


def test_real_change_beside_id_fails(tmp_path):
    a = tree(tmp_path / 'a', {'p.json': '<svg id="ge-svg-AAAAAAAAAAAAAAAAAAAA">Client</svg>'})
    b = tree(tmp_path / 'b', {'p.json': '<svg id="ge-svg-BBBBBBBBBBBBBBBBBBBB">Clients</svg>'})
    assert len(cb.compare(a, b)) == 1


def test_scope_rename_one_to_one_passes(tmp_path):
    a = tree(tmp_path / 'a', {'i.html': '<a class="astro-pjl2nmlj">', 'j.html': '.x:where(.astro-pjl2nmlj){}'})
    b = tree(tmp_path / 'b', {'i.html': '<a class="astro-2ie45bxr">', 'j.html': '.x:where(.astro-2ie45bxr){}'})
    assert cb.compare(a, b) == []


def test_scope_rename_not_one_to_one_fails(tmp_path):
    a = tree(tmp_path / 'a', {'i.html': '<a class="astro-aaaaaaaa"><b class="astro-bbbbbbbb">'})
    b = tree(tmp_path / 'b', {'i.html': '<a class="astro-cccccccc"><b class="astro-cccccccc">'})
    assert len(cb.compare(a, b)) == 1


def test_chunk_rename_same_hash_passes(tmp_path):
    a = tree(tmp_path / 'a', {'_astro/middleware.mtBHOkTK.css': 'a{}', 'i.html': '<link href="/book/_astro/middleware.mtBHOkTK.css">'})
    b = tree(tmp_path / 'b', {'_astro/Page.mtBHOkTK.css': 'a{}', 'i.html': '<link href="/book/_astro/Page.mtBHOkTK.css">'})
    assert cb.compare(a, b) == []


def test_missing_file_fails(tmp_path):
    a = tree(tmp_path / 'a', {'x.html': 'x', 'y.html': 'y'})
    b = tree(tmp_path / 'b', {'x.html': 'x'})
    d = cb.compare(a, b)
    assert len(d) == 1 and 'y.html' in d[0]


def test_pagefind_index_is_ignored(tmp_path):
    # Starlight's search index is compressed and hashed from the pages, which are compared themselves
    a = tree(tmp_path / 'a', {'pagefind/fragment/ru_1090f91.pf_fragment': b'\x1f\x8b1', 'pagefind/pagefind-entry.json': '{"a":1}'})
    b = tree(tmp_path / 'b', {'pagefind/fragment/ru_6213f5d.pf_fragment': b'\x1f\x8b2', 'pagefind/pagefind-entry.json': '{"a":2}'})
    assert cb.compare(a, b) == []


def test_colliding_chunk_names_are_reported(tmp_path):
    """Two chunks with the same hash and extension normalise to one name: neither may hide the other."""
    a, b = tmp_path / 'a', tmp_path / 'b'
    (a / '_astro').mkdir(parents=True)
    (b / '_astro').mkdir(parents=True)
    (a / '_astro' / 'x.mtBHOkTK.css').write_text('one')
    (a / '_astro' / 'z.mtBHOkTK.css').write_text('two')
    (b / '_astro' / 'z.mtBHOkTK.css').write_text('two')
    assert cb.compare(a, b) != []


def test_chunk_rehashed_by_scope_rename_passes(tmp_path):
    # A component moved: its scope class changed, so its CSS chunk got a new hash (roadmap extraction, phase 2).
    a = tree(tmp_path / 'a', {'_astro/index.BtlpO0MZ.css': '.l:where(.astro-bhcmazz2){margin:0}',
                              'r.html': '<link href="/_astro/index.BtlpO0MZ.css"><ul class="astro-bhcmazz2">'})
    b = tree(tmp_path / 'b', {'_astro/index.Chfk0XuA.css': '.l:where(.astro-55rtmjut){margin:0}',
                              'r.html': '<link href="/_astro/index.Chfk0XuA.css"><ul class="astro-55rtmjut">'})
    assert cb.compare(a, b) == []


def test_chunk_rehashed_by_real_change_fails(tmp_path):
    a = tree(tmp_path / 'a', {'_astro/index.BtlpO0MZ.css': '.l:where(.astro-bhcmazz2){margin:0}',
                              'r.html': '<link href="/_astro/index.BtlpO0MZ.css">'})
    b = tree(tmp_path / 'b', {'_astro/index.Chfk0XuA.css': '.l:where(.astro-55rtmjut){margin:1px}',
                              'r.html': '<link href="/_astro/index.Chfk0XuA.css">'})
    assert cb.compare(a, b) == ['differs: _astro/Chfk0XuA.css']


def test_two_rehashed_chunks_of_one_name_stay_unpaired(tmp_path):
    a = tree(tmp_path / 'a', {'_astro/index.AAAAAAAA.css': 'a', '_astro/index.BBBBBBBB.css': 'b'})
    b = tree(tmp_path / 'b', {'_astro/index.CCCCCCCC.css': 'a', '_astro/index.DDDDDDDD.css': 'b'})
    assert len(cb.compare(a, b)) == 4


def test_allow_listed_file(tmp_path):
    a = tree(tmp_path / 'a', {'roadmap/index.html': '<p>a</p>', 'x.html': 'x'})
    b = tree(tmp_path / 'b', {'roadmap/index.html': '<p>b</p>', 'x.html': 'x'})
    assert cb.compare(a, b, allow=('roadmap/index.html',)) == []
    assert cb.compare(a, b) == ['differs: roadmap/index.html']


def test_allow_glob_covers_only_in(tmp_path):
    a = tree(tmp_path / 'a', {'x.html': 'x'})
    b = tree(tmp_path / 'b', {'x.html': 'x', 'src/data/engine.json': '{}'})
    assert cb.compare(a, b, allow=('src/data/engine.json',)) == []


def test_strip_attr(tmp_path):
    a = tree(tmp_path / 'a', {'p.html': '<button type="button">Hide</button>'})
    b = tree(tmp_path / 'b', {'p.html': '<button type="button" data-alt-label="Show">Hide</button>'})
    assert cb.compare(a, b, strip=('data-alt-label',)) == []
    assert len(cb.compare(a, b)) == 1
