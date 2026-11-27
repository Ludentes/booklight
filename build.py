"""The engine's sample book, «The borscht book» (sample/): read the sources, check, render, write src/data and
src/content/docs for `astro build`.

  python -I build.py                 the book
  python -I build.py --strict-text   the gate: a scheme or figure element with no text is an error
  python -I build.py --verbose       also print the warnings
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

if __name__ == '__main__':
    from sample.gen.build import main
    from sample.gen.paths import configure_sample
    configure_sample()
    sys.exit(main(sys.argv[1:]))
