// Section prints for comments (comments design, *When the book changes*): what a step or scheme element says, as two
// short hashes the comments service compares across builds. lp: the label only, so a renumbered step keeps it; fp: the
// label and the prose, so a comment can tell its anchor changed. Text, not markup: a link's target is not its content.
import { createHash } from 'node:crypto';

const ENTITIES: Record<string, string> = { '&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'" };
const norm = (t: string) => t.replace(/\s+/g, ' ').trim();
export const textOf = (html: string): string =>
  norm(html.replace(/<[^>]*>/g, '').replace(/&(amp|lt|gt|quot|#39);/g, (e) => ENTITIES[e]));
export const print = (text: string): string => createHash('sha256').update(norm(text)).digest('hex').slice(0, 12);

const proseOf = (s: { prose?: string; prose_html?: string[] }) =>
  s.prose && s.prose.trim() ? norm(s.prose) : textOf((s.prose_html ?? []).join('\n'));
const prints = (label: string, prose: string) => ({ lp: print(label), fp: print(prose ? `${norm(label)}\n${prose}` : label) });

export const stepPrints = (s: { frm: string; to: string; text: string; prose?: string; prose_html?: string[] }) =>
  prints(`${s.frm} → ${s.to}: ${s.text}`, proseOf(s));
export const schemePrints = (s: { node_label: string; prose?: string; prose_html?: string[] }) =>
  prints(s.node_label ?? '', proseOf(s));
