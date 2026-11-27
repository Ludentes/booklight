"""The engine's stylesheet styles only the engine's own pages; a content project's page kinds keep their rules."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_project_css():
    css = (ROOT / 'site/styles/book.css').read_text(encoding='utf-8')
    assert [w for w in ('page-kind="arch"', 'vnutr', '.arch-', 'cd-table') if w in css] == []
