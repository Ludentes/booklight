// Re-anchoring threads when the book changes (comments design, *When the book changes*). planMigration decides, from
// the anchor map the service applied last and the new one, where each stored thread belongs; migrate applies that to
// the stored documents, before the service listens, so no reader holds a copy while threads move.
import { createHash } from 'node:crypto';
import * as Y from 'yjs';
import { threadsJson, type Actor, type Op } from './model.ts';
import type { CommentsStore } from './store.ts';

type Prints = { fp: string; lp: string };
type Side_ = { page: string; key?: string };
export type AnchorMap = { version: 1; pages: Record<string, Record<string, Prints>>; moves: Array<{ from: Side_; to: Side_ }> };
export type Place = { page: string; key: string };
export type Why = 'line' | 'fp' | 'lp' | 'page-gone' | 'page-follows';
export type Report = {
  moved: Array<{ thread: string; from: Place; to: Place; why: Why }>;
  orphaned: Array<{ thread: string; at: Place }>;
  ambiguous: Array<{ thread: string; at: Place; candidates: Place[] }>;
};
type ThreadJson = { anchor: { kind: string; key: string; label: string }; comments?: Array<{ fp?: string }>; from?: string };

const byPlace = (a: Place, b: Place) => (a.page + '#' + a.key).localeCompare(b.page + '#' + b.key);
const same = (a: Place, b: Place) => a.page === b.page && a.key === b.key;

export function planMigration(prev: AnchorMap | null, next: AnchorMap, docs: Record<string, Record<string, unknown>>): Report {
  const report: Report = { moved: [], orphaned: [], ambiguous: [] };
  const lineFor = (page: string, key?: string) =>
    next.moves.find((m) => m.from.page === page && m.from.key === key);
  const holders = (field: keyof Prints, v: string, page?: string): Place[] =>
    Object.entries(next.pages).filter(([p]) => page === undefined || p === page)
      .flatMap(([p, ks]) => Object.entries(ks).filter(([, x]) => x[field] === v).map(([key]) => ({ page: p, key })))
      .sort(byPlace);
  const pageThreads: Array<[string, string, string | undefined]> = [];
  const followed = new Map<string, Map<string, number>>();   // page → where its threads went by print or line
  const move = (thread: string, from: Place, to: Place, why: Why) => {
    report.moved.push({ thread, from, to, why });
    if ((why === 'fp' || why === 'lp' || why === 'line') && to.page !== from.page) {
      const m = followed.get(from.page) ?? new Map<string, number>(); m.set(to.page, (m.get(to.page) ?? 0) + 1); followed.set(from.page, m);
    }
  };

  for (const [d, threads] of Object.entries(docs)) {
    const pageExists = d in next.pages;
    for (const [id, raw] of Object.entries(threads)) {
      const t = raw as ThreadJson;
      if (t.anchor.kind === 'page') { pageThreads.push([d, id, t.from]); continue; }
      const k = t.anchor.key, here = { page: d, key: k };
      // a thread that went to the index when its page was removed belongs to that page still: lines and prints are
      // read from there, and an index key of the same name is not its anchor
      const o = t.from ?? d, immigrant = t.from !== undefined;
      const cur = immigrant ? undefined : next.pages[d]?.[k];
      // 1. a hand-written line, unless its old place exists again
      const keyLine = next.pages[o]?.[k] ? undefined : lineFor(o, k);
      const pageLine = o in next.pages ? undefined : lineFor(o);
      if (keyLine) { move(id, here, { page: keyLine.to.page, key: keyLine.to.key! }, 'line'); continue; }
      if (pageLine) { move(id, here, { page: pageLine.to.page, key: k }, 'line'); continue; }
      // 2–3. by print: what this place said when the last map was applied (or what its newest comment saw)
      const newest = [...(t.comments ?? [])].reverse().find((c) => c.fp)?.fp;
      const old: Partial<Prints> | undefined = prev?.pages[o]?.[k] ?? (newest ? { fp: newest } : undefined);
      let decided = false, ambiguous: Place[] | null = null;
      if (cur && old?.fp === cur.fp) decided = true;
      else if (old)
        for (const field of ['fp', 'lp'] as const) {
          const v = old[field];
          if (!v) continue;
          const found = holders(field, v, o).length ? holders(field, v, o) : holders(field, v);
          if (found.length === 1) { if (!same(found[0], here)) move(id, here, found[0], field); decided = true; break; }
          if (found.length > 1) { ambiguous = found; break; }
        }
      if (decided) continue;
      if (immigrant) {   // back to its page when that page exists again, else it stays in sight on the index
        if (ambiguous) report.ambiguous.push({ thread: id, at: here, candidates: ambiguous });
        else if (o in next.pages) move(id, here, { page: o, key: k }, 'page-follows');
        else report.orphaned.push({ thread: id, at: here });
        continue;
      }
      // 4. no single match: stays on its page, or goes to the index so it stays in sight
      if (!pageExists) { move(id, here, { page: 'index', key: k }, 'page-gone'); continue; }
      if (ambiguous) report.ambiguous.push({ thread: id, at: here, candidates: ambiguous });
      else if (!cur) report.orphaned.push({ thread: id, at: here });
    }
  }
  for (const [d, id, from] of pageThreads) {
    const here = { page: d, key: 'page' };
    if (from !== undefined) {   // a page thread on the index whose page was removed: back when it returns, or by a line
      const line = from in next.pages ? undefined : lineFor(from);
      if (from in next.pages) move(id, here, { page: from, key: 'page' }, 'page-follows');
      else if (line) move(id, here, { page: line.to.page, key: 'page' }, 'line');
      continue;
    }
    if (d in next.pages) continue;
    const line = lineFor(d);
    if (line) { move(id, here, { page: line.to.page, key: 'page' }, 'line'); continue; }
    let counts = followed.get(d);
    if (!counts?.size && prev?.pages[d]) {
      counts = new Map();
      for (const p of Object.values(prev.pages[d]))
        for (const h of holders('fp', p.fp)) counts.set(h.page, (counts.get(h.page) ?? 0) + 1);
    }
    const ranked = [...(counts ?? new Map<string, number>()).entries()].sort((a, b) => b[1] - a[1]);
    if (ranked.length && (ranked.length === 1 || ranked[0][1] > ranked[1][1])) move(id, here, { page: ranked[0][0], key: 'page' }, 'page-follows');
    else move(id, here, { page: 'index', key: 'page' }, 'page-gone');
  }
  report.moved.sort((a, b) => a.thread.localeCompare(b.thread));
  return report;
}

// A thread as new Yjs types, to insert into another page's document.
function copy(v: unknown): unknown {
  if (v instanceof Y.Map) { const m = new Y.Map<unknown>(); v.forEach((x, k) => m.set(k, copy(x))); return m; }
  if (v instanceof Y.Array) { const a = new Y.Array<unknown>(); a.push(v.toArray().map(copy)); return a; }
  return v;
}
const SYSTEM = { id: 'system', name: 'system', role: 'admin' } as Actor;
const EMPTY: Report = { moved: [], orphaned: [], ambiguous: [] };

export function migrate(store: CommentsStore, mapText: string, opts: { dryRun?: boolean; now: string }):
    { sha: string; report: Report; changed: boolean } {
  const sha = createHash('sha256').update(mapText).digest('hex').slice(0, 12);
  const next = JSON.parse(mapText) as AnchorMap;
  if (next?.version !== 1 || typeof next.pages !== 'object' || !Array.isArray(next.moves)) throw new Error('not an anchor map (version 1)');
  const last = store.lastAnchors();
  if (last?.sha === sha) return { sha, report: EMPTY, changed: false };
  const docs = new Map<string, Y.Doc>();
  const doc = (name: string) => {
    let d = docs.get(name);
    if (!d) { d = new Y.Doc(); const s = store.loadState(name); if (s) Y.applyUpdate(d, s); docs.set(name, d); }
    return d;
  };
  const json: Record<string, Record<string, unknown>> = {};
  for (const name of store.docNames()) json[name] = threadsJson(doc(name));
  const report = planMigration(last?.map ?? null, next, json);
  if (opts.dryRun) return { sha, report, changed: true };
  store.transaction(() => {
    const touched = new Set<string>();
    for (const m of report.moved) {
      const src = doc(m.from.page).getMap<Y.Map<unknown>>('threads');
      const t = src.get(m.thread);
      if (!t) continue;
      const anchor = { ...(t.get('anchor') as object), key: m.to.key };
      if (m.to.page === m.from.page) { t.set('anchor', anchor); t.set('moved_from', m.from); if (m.why !== 'page-gone') t.delete('from'); }
      else {
        const c = copy(t) as Y.Map<unknown>;
        c.set('anchor', anchor); c.set('moved_from', m.from);
        if (m.why === 'page-gone') c.set('from', m.from.page); else c.delete('from');   // re-anchored: no longer «was on»
        doc(m.to.page).getMap('threads').set(m.thread, c);
        src.delete(m.thread);
      }
      touched.add(m.from.page); touched.add(m.to.page);
      store.logOp(m.to.page, SYSTEM, { op: 'move' } as unknown as Op, { thread: m.thread });
    }
    for (const name of touched) store.saveState(name, Y.encodeStateAsUpdate(doc(name)), threadsJson(doc(name)));
    store.saveAnchors(sha, next, report, opts.now);
  });
  return { sha, report, changed: true };
}
