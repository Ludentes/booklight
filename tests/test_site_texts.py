"""i18n Task 5: site/ components and pages carry no Cyrillic outside comments; their texts come from engine.json."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMENTS = re.compile(r'<!--.*?-->|/\*.*?\*/|(?<![:"\'])//[^\n]*', re.S)
CYRILLIC = re.compile('[\u0400-\u04ff]')


def test_site_has_no_cyrillic_text():
    found = []
    for f in sorted((ROOT / 'site').rglob('*')):
        if f.suffix not in ('.astro', '.ts', '.mjs'):
            continue
        for i, line in enumerate(COMMENTS.sub(lambda m: '\n' * m.group(0).count('\n'), f.read_text(encoding='utf-8'))
                                 .split('\n'), 1):
            if CYRILLIC.search(line):
                found.append(f'{f.relative_to(ROOT)}:{i}: {line.strip()[:80]}')
    assert not found, '\n'.join(found)
