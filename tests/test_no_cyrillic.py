"""The engine ships English only (i18n design 27.11, *The work in phases*): no tracked file under the shipped paths
holds a Cyrillic character. A content project's language comes through Site.texts; tests that need Cyrillic input
spell it with \\u escapes. docs/ is history and is not shipped."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = ['bookengine', 'site', 'tests', 'tools', 'sample', 'scripts', 'src', 'build.py', 'astro.config.mjs', 'README.md']
CYRILLIC = re.compile('[\u0400-\u04ff]')


def test_no_cyrillic():
    files = subprocess.run(['git', 'ls-files', '--', *SHIPPED], cwd=ROOT, capture_output=True, text=True,
                           check=True).stdout.split()
    hits = []
    for name in files:
        try:
            text = (ROOT / name).read_text(encoding='utf-8')
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        hits += [f'{name}:{i}' for i, line in enumerate(text.splitlines(), 1) if CYRILLIC.search(line)]
    assert hits == [], 'Cyrillic in shipped files:\n' + '\n'.join(hits)
