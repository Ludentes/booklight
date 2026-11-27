# -*- coding: utf-8 -*-
"""The borscht sample's Mermaid renderer (the Site's render_script): local mermaid-cli, nothing leaves the machine.

    python -I tools/render.py svg <outdir>   every «## Process N.» block of sample/sources/processes.md -> <outdir>/dN.svg
    python -I tools/render.py check          the same into a temp folder; writes nothing
    python -I tools/render.py schemes        sample/sources/fig/*.mmd -> the .svg beside each (committed)

A render is valid when mmdc returned 0 and the output starts with <svg.
"""
import json
import os
import pathlib
import re
import sys
import subprocess
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE.parent / 'sample/sources/processes.md'
FIG = HERE.parent / 'sample/sources/fig'
MMDC = ['pnpm', 'dlx', '@mermaid-js/mermaid-cli@11.4.2']  # local; the version is pinned


def chrome():
    # the browser for puppeteer: $MMDC_CHROME or the newest Chromium Playwright has already downloaded
    # (puppeteer does not download its own Chrome)
    if os.environ.get('MMDC_CHROME'):
        return os.environ['MMDC_CHROME']
    found = sorted(pathlib.Path.home().glob('.cache/ms-playwright/chromium-*/chrome-linux*/chrome'),
                   key=lambda x: int(re.search(r'chromium-(\d+)', str(x)).group(1)))
    if not found:
        sys.exit('render: no Chromium found — set MMDC_CHROME=/path/to/chrome')
    return str(found[-1])

WRAP = 30  # characters per label line in the render; the sources and d?.mmd stay as they are
FONT_PX = 32  # twice mermaid's default font (16). Labels are narrower (WRAP) and actors denser (actorMargin, width), so the
# figure grows little in width while its text on a PDF page is almost twice as large.
# fontSize is a top-level key: mermaid 11.4 does not apply themeVariables.fontSize to messages
RENDER_SCALE = 1  # mmdc's -s; at 32px and 7–8 pt on the page this is ~300 dpi (scale 2 overflows Pillow's limit on large diagrams)
MERMAID_CFG = {
    'fontSize': FONT_PX,
    'sequence': {'useMaxWidth': False, 'actorFontSize': FONT_PX, 'messageFontSize': FONT_PX, 'noteFontSize': FONT_PX,
                 'actorMargin': 10, 'width': 100},
}


def wrapped(src):
    """Long messages and notes wrap in the render (<br/> at a word boundary): mermaid does not wrap them itself."""
    out = []
    for line in src.splitlines():
        m = re.match(r'^(\s*(?:Note over [^:]+|Note (?:left|right) of [^:]+|[^:]*?(?:->>|-->>|->|-->|-x|--x)[^:]+)):(.*)$', line)
        if m and len(m.group(2)) > WRAP:
            words, rows, cur = m.group(2).split(' '), [], ''
            for w in words:
                if cur and len(cur) + 1 + len(w) > WRAP:
                    rows.append(cur)
                    cur = w
                else:
                    cur = (cur + ' ' + w) if cur else w
            rows.append(cur)
            line = m.group(1) + ':' + '<br/>'.join(rows)
        out.append(line)
    return '\n'.join(out) + '\n'


SECTION = re.compile(r'^## Process (\d+)\.', re.M)


def blocks() -> dict[int, str]:
    """Process number -> its mermaid block; a section with no block or two is an error naming it."""
    text = SRC.read_text(encoding='utf-8')
    heads = list(SECTION.finditer(text))
    out = {}
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        found = re.findall(r'```mermaid\r?\n(.*?)\r?\n```', text[h.end():end], flags=re.S)
        if len(found) != 1:
            sys.exit(f'render: {SRC.name}: Process {h.group(1)} has {len(found)} mermaid blocks, expected 1')
        out[int(h.group(1))] = found[0].strip() + '\n'
    return out


def mmdc(jobs: list[tuple[str, pathlib.Path]], wrap: bool) -> int:
    """Render (mermaid text, output .svg) pairs; returns the number that failed."""
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        cfg = pathlib.Path(tmp) / 'puppeteer.json'
        cfg.write_text(json.dumps({'executablePath': chrome(), 'args': ['--no-sandbox']}))
        mcfg = pathlib.Path(tmp) / 'mermaid.json'
        mcfg.write_text(json.dumps(MERMAID_CFG if wrap else {}))
        for k, (text, out) in enumerate(jobs):
            src = pathlib.Path(tmp) / f'in{k}.mmd'
            src.write_text(wrapped(text) if wrap else text, encoding='utf-8')
            r = subprocess.run(MMDC + ['-p', str(cfg), '-c', str(mcfg), '-i', str(src), '-o', str(out), '-b', 'white',
                                       '-s', str(RENDER_SCALE)], capture_output=True, text=True, timeout=300)
            data = out.read_bytes() if out.exists() else b''
            if r.returncode != 0 or not data.lstrip().startswith(b'<svg'):
                bad += 1
                print(f'{out.name}: FAIL — mmdc {r.returncode}: {(r.stderr or r.stdout).strip()[:600]}')
            else:
                print(f'{out.name}: OK')
    return bad


def render_svg(outdir: pathlib.Path) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    return mmdc([(text, outdir / f'd{n}.svg') for n, text in blocks().items()], wrap=True)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'svg' and len(sys.argv) == 3:
        sys.exit(1 if render_svg(pathlib.Path(sys.argv[2])) else 0)
    elif cmd == 'check':
        with tempfile.TemporaryDirectory() as t:
            sys.exit(1 if render_svg(pathlib.Path(t)) else 0)
    elif cmd == 'schemes':
        jobs = [(m.read_text(encoding='utf-8'), m.with_suffix('.svg')) for m in sorted(FIG.glob('*.mmd'))]
        sys.exit(1 if mmdc(jobs, wrap=False) else 0)
    else:
        print(__doc__)
        sys.exit(2)
