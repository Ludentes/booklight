# -*- coding: utf-8 -*-
"""Generate an activity-style process map (.drawio) from a spec module, then export it with the local
draw.io desktop CLI (offline, under xvfb). Our own generator and content; no outside renderer.

    python3 -I gen_drawio.py d4_spec.py            -> d4.drawio, d4.svg, d4.pdf, d4.png (via SVG + Chromium)
Spec module defines: TITLE, ACTORS {key: (label, fill, stroke)}, PHASES [ {title, fill, stroke, steps:[...]} ],
EDGES [(from, to, label)], PANEL (title, [lines]), OUT (basename).
Optional: SEQ (path to the .mmd of the sequence diagram, relative to the spec), SEQ_PREFIX ('4'),
NORMS {key: (citation with the act name, what the norm requires, public URL)}.
A step: dict(id, text, actor, row=0, col=0, kind='step'|'decision', norms=[keys], ref='practice or contract term',
link='/book/page/' — a box that stands for another book page, such as a scheme;
show_norms=False — the box's norms go to the norms panel and the book's steps, not into the box label).
With SEQ, a step id that is a number must be a step of that sequence diagram (its autonumber); a step the
sequence diagram has no arrow for carries a letter suffix ('31a'). Every norm key must exist and every NORMS
entry must be used; the map gets a norms panel (NORMS_TITLE) listing each norm with what it requires and a link.
"""
import html, importlib.util, pathlib, re, subprocess, sys

COL_W, BOX_W, BOX_H, ROW_H, TAG_H = 235, 200, 96, 150, 20
PHASE_PAD, PHASE_GAP, TITLE_H = 24, 46, 26
ANCHOR = 'p'   # the book's step-anchor letter (the engine's notation.anchor): a box links to #<ANCHOR><process>-<step>
NORMS_TITLE = '<b>Norms</b> — what each norm the steps cite requires; the link leads to the official text'

def load(path):
    spec = importlib.util.spec_from_file_location('spec', path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def esc(s): return html.escape(s, quote=True)

def check(m, spec_dir):
    """Fail loudly: unknown norm keys, unused norms, step ids that are not steps of the sequence diagram."""
    errs, used = [], set()
    norms = all_norms(m)
    seq = None
    if getattr(m, 'SEQ', None):
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        import seq_steps
        seq = {str(n) for n, *_ in seq_steps.steps(spec_dir / m.SEQ)}
    for p in m.PHASES:
        for st in p['steps']:
            for k in st.get('norms', []):
                if k not in norms: errs.append(f'{st["id"]}: unknown norm {k}')
                used.add(k)
            if seq is not None and st.get('kind') != 'decision' and re.fullmatch(r'\d+', st['id']) and st['id'] not in seq:
                errs.append(f'{st["id"]}: not a step of {m.SEQ}')
    for k in getattr(m, 'NORMS', {}):
        if k not in used: errs.append(f'norm {k} is not cited by any step')
    if errs:
        sys.exit('spec errors:\n  ' + '\n  '.join(errs))

def all_norms(m):
    """The shared library (norms_lib.py) plus the spec's own NORMS; the spec wins on a clash."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import norms_lib
    return {**norms_lib.NORMS, **getattr(m, 'NORMS', {})}

def used_norms(m):
    lib, out = all_norms(m), {}
    for p in m.PHASES:
        for st in p['steps']:
            for k in st.get('norms', []):
                out.setdefault(k, lib[k])
    return out

def ref_text(m, st):
    norms = all_norms(m)
    parts = [norms[k][0] for k in st.get('norms', [])] if st.get('show_norms', True) else []   # show_norms=False: norms panel only
    if st.get('ref'): parts.append(st['ref'])
    return '; '.join(parts)

def build(m, link_base=None):
    """The .drawio XML. With link_base, every step box becomes a linked UserObject
    (link=f"{link_base}#{ANCHOR}{SEQ_PREFIX}-{step}"), which the draw.io export turns into an SVG <a>;
    the default output is byte-identical to build(m)."""
    cells, bg, n = [], [], [1]
    prefix = getattr(m, 'SEQ_PREFIX', None)
    def nid():
        n[0] += 1; return f'c{n[0]}'
    def vertex(value, style, x, y, w, h, cid=None, layer=None, link=None):
        cid = cid or nid()
        geom = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        if link is None:
            cell = f'<mxCell id="{cid}" value="{esc(value)}" style="{style}" vertex="1" parent="1">{geom}</mxCell>'
        else:
            cell = (f'<UserObject label="{esc(value)}" link="{esc(link)}" id="{cid}">'
                    f'<mxCell style="{style}" vertex="1" parent="1">{geom}</mxCell></UserObject>')   # the id is the UserObject's only: a repeated id makes draw.io drop every edge to the box
        (bg if layer == 'bg' else cells).append(cell)
        return cid
    def step_link(s):
        if link_base is None or prefix is None or s.get('kind') == 'decision':
            return None
        if s.get('link'):   # a box that stands for another book page (a scheme), e.g. '/schemes/identification/'
            return link_base.split('/processes/')[0] + s['link']
        sid = re.match(r'(\d+)', s['id'])
        return f'{link_base}#{ANCHOR}{prefix}-{sid.group(1)}' if sid else None
    x0, y = 0, 0
    width = max(max(s.get('col', 0) for s in p['steps']) for p in m.PHASES) + 1
    W = width * COL_W + 2 * PHASE_PAD
    vertex(f'<b>{m.TITLE}</b>', 'rounded=1;whiteSpace=wrap;html=1;fillColor=#E8F0E6;strokeColor=#82B366;fontSize=22;', x0, y, W, 60)
    y += 90
    # legend
    lx = x0
    for key, (label, fill, stroke) in m.ACTORS.items():
        vertex(label, f'rounded=1;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};fontSize=12;fontStyle=1;', lx, y, 150, 40)
        lx += 165
    y += 80
    ids, pos = {}, {}
    for pi, p in enumerate(m.PHASES):
        rows = max(s.get('row', 0) for s in p['steps']) + 1
        h = TITLE_H + rows * ROW_H + PHASE_PAD
        vertex('', f'rounded=1;whiteSpace=wrap;html=1;fillColor={p["fill"]};strokeColor={p["stroke"]};opacity=35;arcSize=4;', x0, y, W, h, layer='bg')
        vertex(f'<b>{p["title"]}</b>', 'text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;fontSize=14;', x0 + 12, y + 4, W - 24, 22)
        for s in p['steps']:
            sx = x0 + PHASE_PAD + s.get('col', 0) * COL_W
            sy = y + TITLE_H + 18 + s.get('row', 0) * ROW_H
            pos[s['id']] = (pi, s.get('row', 0), s.get('col', 0))
            sid = f'{m.SEQ_PREFIX}.{s["id"]}' if getattr(m, 'SEQ_PREFIX', None) else s['id']
            label = f'<b>{sid}.</b> {s["text"]}'
            ref = ref_text(m, s)
            if ref:
                label += f'<br><font color="#5f5d56" style="font-size:10px">{ref}</font>'
            if s.get('kind') == 'decision':
                ids[s['id']] = vertex(s['text'], 'rhombus;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#666666;fontSize=11;', sx + 20, sy - 6, BOX_W - 40, BOX_H + 12)
            else:
                ids[s['id']] = vertex(label, 'rounded=1;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#666666;fontSize=11;align=left;verticalAlign=middle;spacingLeft=6;', sx, sy, BOX_W, BOX_H, link=step_link(s))
                a = m.ACTORS[s['actor']]
                vertex(a[0], f'rounded=0;whiteSpace=wrap;html=1;fillColor={a[1]};strokeColor={a[2]};fontSize=10;fontStyle=1;', sx + BOX_W - 140, sy - TAG_H + 4, 135, TAG_H)
        y += h + PHASE_GAP
    edges = []
    for e in m.EDGES:
        f, t, lab = e[:3]
        sf, st = pos[f], pos[t]
        if len(e) > 3: anchor = e[3]
        elif sf[0] == st[0] and sf[1] == st[1] and st[2] > sf[2]: anchor = 'exitX=1;exitY=0.5;entryX=0;entryY=0.5;'
        elif sf[0] == st[0] and st[1] < sf[1]: anchor = 'exitX=0.5;exitY=0;entryX=0.5;entryY=1;'
        else: anchor = 'exitX=0.5;exitY=1;entryX=0.5;entryY=0;'
        edges.append(f'<mxCell id="{nid()}" value="{esc(lab)}" style="edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;fontSize=10;labelBackgroundColor=#FFFFFF;{anchor}" edge="1" parent="1" source="{ids[f]}" target="{ids[t]}"><mxGeometry relative="1" as="geometry"/></mxCell>')
    cells[:0] = bg + edges  # phase backgrounds, then arrows, then boxes: arrows sit under the boxes
    if getattr(m, 'PANEL', None):
        title, lines = m.PANEL
        body = f'<b>{title}</b><br><br>' + '<br>'.join(f'• {l}' for l in lines)
        vertex(body, 'rounded=1;whiteSpace=wrap;html=1;fillColor=#E1D5E7;strokeColor=#9673A6;opacity=60;align=left;verticalAlign=top;spacing=12;fontSize=11;', x0 + W + 40, 170, 360, 60 + sum(15 * -(-len(l) // 50) + 2 for l in lines))  # ~50 chars a line at 11 px in 336 px
    norms = used_norms(m)
    if norms:
        vertex(NORMS_TITLE, 'text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;fontSize=14;', x0, y, W, 26)
        y += 34
        NW, NH, GAP = (W - 20) // 2, 64, 8
        for i, (k, (cite, gist, url)) in enumerate(norms.items()):
            cx, cy = x0 + (i % 2) * (NW + 20), y + (i // 2) * (NH + GAP)
            body = f'<b><a href="{url}">{cite}</a></b> — {gist}' if url else f'<b>{cite}</b> — {gist}'
            vertex(body, 'rounded=1;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#B3B3B3;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;', cx, cy, NW, NH)
        y += ((len(norms) + 1) // 2) * (NH + GAP)
    xml = ('<mxfile host="booklight"><diagram name="' + esc(m.TITLE) + '"><mxGraphModel grid="0" page="0"><root>'
           '<mxCell id="0"/><mxCell id="1" parent="0"/>' + ''.join(cells) + '</root></mxGraphModel></diagram></mxfile>')
    return xml

def main():
    spec = pathlib.Path(sys.argv[1]).resolve(); m = load(spec); check(m, spec.parent)
    out = spec.parent / m.OUT
    out.with_suffix('.drawio').write_text(build(m), encoding='utf-8')
    for fmt in ('svg', 'pdf'):
        subprocess.run(['xvfb-run', '-a', 'drawio', '--no-sandbox', '-x', '-f', fmt, '-o', str(out.with_suffix('.' + fmt)), str(out.with_suffix('.drawio'))],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('written', out.with_suffix('.drawio'), '+ svg, pdf')

if __name__ == '__main__':
    main()
