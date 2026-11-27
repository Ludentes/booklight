"""sample/sources/glossary.tsv: term TAB definition, one per line; «#» lines are comments."""
from __future__ import annotations

from bookengine.config import site


def load_glossary() -> list[tuple[str, str]]:
    out = []
    for i, line in enumerate((site().source_root / 'glossary.tsv').read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        cols = line.split('\t')
        if len(cols) != 2:
            raise ValueError(f'glossary.tsv:{i}: expected term<TAB>definition, got {len(cols)} columns')
        out.append((cols[0].strip(), cols[1].strip()))
    return out
