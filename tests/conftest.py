"""Every engine unit test runs against its own Site (tests/unit_site.py), never the sample book's or a content project's."""
import tempfile
from pathlib import Path

from bookengine.config import configure
from unit_site import unit_site

configure(unit_site(Path(tempfile.mkdtemp(prefix='book-engine-unit-'))))
def marked_catalogue(tmp_path):
    """A content catalogue mapping every registry key to «⟦key⟧» (plural keys: every form), so a test can see which
    key produced a text and that no engine literal slipped past the catalogue. Returns its path."""
    import json
    from bookengine.texts import _registry
    marked = {k: ({f: f'⟦{k}⟧' for f in v} if isinstance(v, dict) else f'⟦{k}⟧') for k, v in _registry().items()}
    path = tmp_path / 'marked.json'
    path.write_text(json.dumps(marked, ensure_ascii=False), encoding='utf-8')
    return path
