"""The auth service's own tests (auth/test/*.test.ts, node --test) as part of the one test command."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_auth_service_node_tests():
    tests = sorted(str(p) for p in (ROOT / 'auth' / 'test').glob('*.test.ts'))
    assert tests, 'no auth tests found'
    r = subprocess.run(['node', '--test', *tests], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
