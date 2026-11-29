"""The comments service's own tests (comments/test/*.test.ts, node --test) as part of the one test command."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMENTS = ROOT / 'comments'


def test_comments_service_node_tests():
    assert (COMMENTS / 'node_modules').is_dir(), 'run: pnpm --dir comments install --frozen-lockfile'
    tests = sorted(str(p) for p in (COMMENTS / 'test').glob('*.test.ts'))
    assert tests, 'no comments tests found'
    r = subprocess.run(['node', '--test', *tests], cwd=COMMENTS, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
