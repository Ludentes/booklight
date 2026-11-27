"""dev/vendor.sh copies one engine commit (bookengine/ and site/) into a content project's book/engine/ with VERSION and
SHA256SUMS, and refuses what would lose work (engine design 26.11, *Error handling*)."""
import subprocess
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parent.parent


def run(*args, cwd=None):
    return subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)


@pytest.fixture
def engine(tmp_path):
    """A clone of this repo at HEAD with its vendor.sh, so a test can dirty it."""
    e = tmp_path / 'engine'
    assert run('git', 'clone', '-q', str(ENGINE), str(e)).returncode == 0
    return e


def vendor(engine, sha, book):
    return run('bash', str(engine / 'dev' / 'vendor.sh'), sha, str(book))


def head(engine):
    return run('git', '-C', str(engine), 'rev-parse', 'HEAD').stdout.strip()


def test_vendor_writes_version_and_sums(engine, tmp_path):
    book = tmp_path / 'book'
    book.mkdir()
    r = vendor(engine, head(engine), book)
    assert r.returncode == 0, r.stderr
    v = book / 'engine'
    assert (v / 'VERSION').read_text().strip() == head(engine)
    files = sorted(p.relative_to(v).as_posix() for p in v.rglob('*') if p.is_file() and p.name not in ('VERSION', 'SHA256SUMS'))
    assert files and all(f.startswith(('bookengine/', 'site/')) for f in files)
    listed = sorted(line.split('  ', 1)[1] for line in (v / 'SHA256SUMS').read_text().splitlines())
    assert listed == files
    assert run('sha256sum', '--quiet', '-c', 'SHA256SUMS', cwd=v).returncode == 0


def test_vendor_refuses_dirty_engine(engine, tmp_path):
    (engine / 'stray.txt').write_text('x')
    r = vendor(engine, head(engine), tmp_path / 'book')
    assert r.returncode != 0 and 'engine repo has uncommitted changes' in r.stderr


def test_vendor_refuses_unknown_sha(engine, tmp_path):
    r = vendor(engine, '0' * 40, tmp_path / 'book')
    assert r.returncode != 0 and 'unknown engine commit' in r.stderr


def test_vendor_refuses_hand_edited_vendor(engine, tmp_path):
    book = tmp_path / 'book'
    book.mkdir()
    assert vendor(engine, head(engine), book).returncode == 0
    f = next(p for p in (book / 'engine' / 'bookengine').rglob('*.py'))
    f.write_text(f.read_text() + '\n# edited in docs\n')
    r = vendor(engine, head(engine), book)
    assert r.returncode != 0 and 'book/engine was edited by hand' in r.stderr


def test_vendor_ignores_pycache(engine, tmp_path):
    """Importing the vendored package leaves __pycache__ in book/engine; that is not a hand edit."""
    book = tmp_path / 'book'
    book.mkdir()
    assert vendor(engine, head(engine), book).returncode == 0
    cache = book / 'engine' / 'bookengine' / '__pycache__'
    cache.mkdir()
    (cache / 'model.cpython-312.pyc').write_bytes(b'x')
    r = vendor(engine, head(engine), book)
    assert r.returncode == 0, r.stderr


def test_failed_vendor_keeps_the_old_copy(engine, tmp_path):
    """A commit that exists but has no bookengine/ fails, and book/engine stays as it was."""
    book = tmp_path / 'book'
    book.mkdir()
    assert vendor(engine, head(engine), book).returncode == 0
    tip = head(engine)
    # a commit with no engine in it: an orphan holding one file, made in the clone so any history has one
    g = ['git', '-C', str(engine), '-c', 'user.name=t', '-c', 'user.email=t@example.com']
    assert run(*g, 'checkout', '-q', '--orphan', 'empty').returncode == 0
    assert run(*g, 'rm', '-rq', '--cached', '.').returncode == 0
    (engine / 'NOTE').write_text('no engine here\n')
    assert run(*g, 'add', 'NOTE').returncode == 0 and run(*g, 'commit', '-qm', 'empty').returncode == 0
    empty = head(engine)
    assert run(*g, 'checkout', '-qf', tip).returncode == 0 and run(*g, 'clean', '-qfd').returncode == 0
    r = vendor(engine, empty, book)
    assert r.returncode != 0
    assert (book / 'engine' / 'VERSION').read_text().strip() == tip
    assert run('sha256sum', '--quiet', '-c', 'SHA256SUMS', cwd=book / 'engine').returncode == 0
