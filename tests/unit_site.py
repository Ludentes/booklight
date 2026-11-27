"""The unit tests' own Site: every path under one temp folder, so no unit test reads or writes the sample book."""
from pathlib import Path

from bookengine.config import Site


def unit_site(root: Path) -> Site:
    return Site(data=root / 'src/data', content=root / 'src/content/docs', public_fig=root / 'public/fig',
                public_svg=root / 'public/svg', base='/book', prose=root / 'prose', source_root=root,
                scheme_slugs={'I': 'identification', 'A': 'authentication'}, deploy_letters=(),
                render_script=root / 'render.py', activity_dir=root, link_rules=())
