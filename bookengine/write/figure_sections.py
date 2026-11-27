"""Commentary sections under a process's figure cards (plan Task 8b; text with full legal grounding for
every diagram). A figure's .mmd beside its SVG carries ref lines (`%% ref <node> <key>`); each key is a section
«r1:free» (the figure's file prefix, then the key) with the node highlighted in the figure's view."""
from __future__ import annotations

from bookengine.model import ref_anchor, ref_label
from bookengine.model import Figure
from bookengine.mmd import node_labels, parse_refs
from bookengine.write.views import view_id


def fig_letter(f: Figure) -> str:
    """'r1-coin.svg' -> 'r1'."""
    return f.src.stem.split('-')[0].lower()


def figure_refs(f: Figure) -> tuple[dict[str, list[str]], dict[str, str]]:
    mmd = f.src.with_suffix('.mmd')
    if not mmd.is_file():
        return {}, {}
    text = mmd.read_text(encoding='utf-8')
    return parse_refs(text), node_labels(text)


def figure_sections(f: Figure, texts: dict[str, str], linked) -> list[dict]:
    """linked(text, where) -> [paragraph html] (process_json's link_refs wrapper)."""
    letter = fig_letter(f)
    refs, labels = figure_refs(f)
    out = []
    for node, keys in refs.items():
        for key in keys:
            label = ref_label(letter, key)
            prose = texts.get(key, '')
            out.append({'id': ref_anchor(letter, key), 'label': label, 'key': key, 'node': node,
                        'node_label': labels.get(node, ''), 'prose': prose,
                        'prose_html': linked(prose, label) if prose else [], 'figures_view': None,
                        'view': view_id(f)})
    return out
