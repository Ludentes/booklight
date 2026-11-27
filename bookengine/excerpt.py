"""Task 8. Per-step excerpt: a 640-px SVG slice of the sequence diagram around one step.

The excerpt shows only the participants of steps n−1, n and n+1 as columns, with the step's
arrow at full opacity (class "ex-focus") and its neighbours faded (class "ex-fade", inline
opacity 0.35 as a fallback, so the site's CSS can theme them). Labels wrap at 34 characters,
so the viewBox height grows with the text. A self-arrow (frm == to) is drawn as a loop.
Every text node is escaped. Pure standard library; no mermaid.
"""
from __future__ import annotations

from xml.sax.saxutils import escape

from bookengine.model import Process, Step
from bookengine.texts import t

WIDTH = 640
MARGIN = 16
WRAP = 34
LINE_H = 14
LABEL_PAD = 6
HEAD_H = 34
ROW_GAP = 10
LOOP_W = 22
LOOP_H = 22
CHAR_W = 7.0        # conservative width of one 12 px system-ui character (Cyrillic included)
HEAD_CHAR_W = 7.6   # the same, bold

STYLE = (
    '<style>'
    'text{font-family:system-ui,sans-serif;font-size:12px}'
    '.ex-head{font-weight:600;fill:currentColor}'
    '.ex-focus{stroke:currentColor;fill:currentColor}'
    '.ex-fade{stroke:currentColor;fill:currentColor}'
    '.ex-line{stroke:currentColor;stroke-opacity:.45;stroke-dasharray:4 4;fill:none}'
    '</style>'
)


def _wrap(text: str, width: int = WRAP) -> list[str]:
    """Greedy word wrap; a word longer than `width` is hard-split so no line exceeds it."""
    lines: list[str] = []
    for word in text.split():
        while len(word) > width:
            lines.append(word[:width])
            word = word[width:]
        if not word:
            continue
        if lines and len(lines[-1]) + 1 + len(word) <= width:
            lines[-1] += ' ' + word
        else:
            lines.append(word)
    return lines or ['']


def excerpt(process: Process, n: int) -> str:
    by_n = {s.n: s for s in process.steps}
    if n not in by_n:
        raise ValueError(t('excerpt.msg.no_step', p=process.n, n=n))
    # step 1 has no n−1 and the last step no n+1: show what exists
    steps = [by_n[k] for k in (n - 1, n, n + 1) if k in by_n]

    involved: list[str] = []
    for s in steps:
        for alias in (s.frm, s.to):
            if alias not in involved:
                involved.append(alias)

    col_w = (WIDTH - 2 * MARGIN) / len(involved)
    x = {a: MARGIN + col_w * (i + 0.5) for i, a in enumerate(involved)}
    # headers wrap to their own column, so neighbours never run into each other
    head_wrap = max(6, int((col_w - 6) / HEAD_CHAR_W))
    heads = {a: _wrap(process.actors.get(a, a), head_wrap) for a in involved}
    head_h = max(len(v) for v in heads.values()) * LINE_H + 20

    def fit(s: Step) -> tuple[list[str], float]:
        """Wrap the label to the room it has (never over WRAP) and keep it inside the frame."""
        if s.frm == s.to:
            room = WIDTH - 2 * MARGIN
            centre = x[s.frm] + LOOP_W / 2
        else:
            room = max(abs(x[s.to] - x[s.frm]), col_w) - 8
            centre = (x[s.frm] + x[s.to]) / 2
        lines = _wrap(s.text, min(WRAP, max(12, int(room / CHAR_W))))
        half = max(len(l) for l in lines) * CHAR_W / 2
        centre = min(max(centre, MARGIN + half), WIDTH - MARGIN - half)
        return lines, centre

    # first pass: row heights, so the viewBox is exact
    rows: list[tuple[Step, list[str], float, int]] = []
    for s in steps:
        lines, centre = fit(s)
        label_h = len(lines) * LINE_H + LABEL_PAD
        row_h = label_h + (LOOP_H + 8 if s.frm == s.to else 12)
        rows.append((s, lines, centre, row_h))
    bottom = head_h + sum(r[3] for r in rows) + len(rows) * ROW_GAP
    height = bottom - ROW_GAP + 4

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" '
        f'viewBox="0 0 {WIDTH} {height}" font-family="system-ui" role="img">',
        STYLE,
    ]
    for a in involved:
        for i, line in enumerate(heads[a]):
            parts.append(f'<text class="ex-head" x="{x[a]:.1f}" y="{18 + i * LINE_H}" text-anchor="middle">'
                         f'{escape(line)}</text>')
    parts.append(f'<line class="ex-line" x1="{MARGIN}" y1="{head_h - 8}" '
                 f'x2="{WIDTH - MARGIN}" y2="{head_h - 8}"/>')
    for a in involved:
        parts.append(f'<line class="ex-line" x1="{x[a]:.1f}" y1="{head_h - 8}" '
                     f'x2="{x[a]:.1f}" y2="{bottom - ROW_GAP:.1f}"/>')

    y = head_h
    for s, lines, mid, row_h in rows:
        cls = 'ex-focus' if s.n == n else 'ex-fade'
        opacity = '1' if s.n == n else '0.35'
        g = [f'<g class="{cls}" opacity="{opacity}">']
        arrow_y = y + len(lines) * LINE_H + LABEL_PAD
        if s.frm == s.to:   # self-arrow: a loop off the lifeline and back
            cx = x[s.frm]
            g.append(f'<path d="M{cx:.1f},{arrow_y:.1f} h{LOOP_W} v{LOOP_H} h{-LOOP_W}" fill="none"/>')
            g.append(f'<polygon points="{cx - 4:.1f},{arrow_y + LOOP_H:.1f} '
                     f'{cx + 4:.1f},{arrow_y + LOOP_H:.1f} {cx:.1f},{arrow_y + LOOP_H + 7:.1f}"/>')
        else:
            x1, x2 = x[s.frm], x[s.to]
            g.append(f'<line x1="{x1:.1f}" y1="{arrow_y:.1f}" x2="{x2:.1f}" y2="{arrow_y:.1f}"/>')
            tip, flip = (x2, 1) if x2 > x1 else (x2, -1)
            g.append(f'<polygon points="{tip:.1f},{arrow_y - 4:.1f} {tip:.1f},{arrow_y + 4:.1f} '
                     f'{tip - 8 * flip:.1f},{arrow_y:.1f}"/>')
        for i, line in enumerate(lines):
            g.append(f'<text x="{mid:.1f}" y="{y + LINE_H * (i + 1):.1f}" '
                     f'text-anchor="middle">{escape(line)}</text>')
        g.append('</g>')
        parts.extend(g)
        y += row_h + ROW_GAP

    parts.append('</svg>')
    return ''.join(parts)
