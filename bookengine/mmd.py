"""Mermaid text helpers: a scheme map's ref lines («%% ref <node id> <key>») and its node labels."""
from __future__ import annotations

import re

REF_LINE = re.compile(r'^\s*%%\s*ref\s+([A-Za-z][A-Za-z0-9_]*)\s+(\S+)\s*$', re.M)
# a node definition: id, an opening shape bracket, an optionally quoted label, the closing bracket
# a quoted label runs to its closing quote (it may hold «[not in demo]» or parentheses); an unquoted one to the bracket
NODE = re.compile(r'(?<![A-Za-z0-9_])([A-Za-z][A-Za-z0-9_]*)(?:\(\[|\[\[|\[|\{|\()'
                  r'(?:"(.*?)"|([^"\]\)}]*?))(?:\]\)|\]\]|\]|\}|\))')


def parse_refs(mmd: str) -> dict[str, list[str]]:
    """Node id -> its keys. One node may carry several keys (a box drawing two routes); a key used twice is an error."""
    out: dict[str, list[str]] = {}
    seen: dict[str, str] = {}
    for node, key in REF_LINE.findall(mmd):
        if key in seen:
            raise ValueError(f'ref key «{key}» on two nodes: {seen[key]} and {node}')
        seen[key] = node
        out.setdefault(node, []).append(key)
    return out


def node_labels(mmd: str) -> dict[str, str]:
    """Node id -> its label as text (<br/> as a space); the first definition of a node wins."""
    out: dict[str, str] = {}
    for line in mmd.splitlines():
        if line.lstrip().startswith('%%') or re.match(r'\s*(classDef|class|style|linkStyle)\b', line):
            continue
        st = re.match(r'\s*state\s+"(.*?)"\s+as\s+([A-Za-z][A-Za-z0-9_]*)', line)   # stateDiagram: state "Label" as Id
        if st:
            out.setdefault(st.group(2), re.sub(r'\s+', ' ', st.group(1)).strip())
            continue
        line = re.sub(r'-->\|[^|]*\|', '-->', line)   # edge labels aren't nodes
        for m in NODE.finditer(line):
            node, label = m.group(1), m.group(2) if m.group(2) is not None else m.group(3)
            if node not in out and label:
                out[node] = re.sub(r'\s+', ' ', re.sub(r'<br\s*/?>', ' ', label)).strip()
    return out
