// The comments database (comments design, *Storage*, *Log*, *Export*): one SQLite file holding each page's Yjs state
// with a plain JSON snapshot of it, hidden texts and earlier wordings (never sent to readers), and a log of who did
// what, without any text.
import { DatabaseSync } from 'node:sqlite';
import type { Actor, Op, Side } from './model.ts';
import type { AnchorMap, Report } from './migrate.ts';

export type OpRow = {
  at: string; document: string; identity_id: string; name: string; role: string; op: string;
  thread: string | null; comment: string | null;
};
export type CommentsStore = {
  side: Side;
  loadState(name: string): Uint8Array | null;
  saveState(name: string, state: Uint8Array, snapshot: object): void;
  logOp(document: string, who: Actor & { guestName?: string }, op: Op, result: { thread?: string; comment?: string }, opid?: string): void;
  // the answer an op with this id from this identity got, if it was applied: a retry gets it again, unapplied
  findOp(identity: string, opid: string): Record<string, unknown> | null;
  // fn's writes all commit, or none do (fn throws: rolled back, rethrown)
  transaction<T>(fn: () => T): T;
  docNames(): string[];
  // the anchor map applied last, and what applying it did (comments design, *When the book changes*)
  lastAnchors(): { sha: string; map: AnchorMap } | null;
  saveAnchors(sha: string, map: AnchorMap, report: Report, at: string): void;
  lastReport(): Report | null;
  ops(): OpRow[];
  edits(comment: string): Array<{ text: string; at: string }>;
  exportAll(withHidden: boolean): Record<string, unknown>;
  close(): void;
};

export function openCommentsStore(path: string): CommentsStore {
  const db = new DatabaseSync(path);
  db.exec(`PRAGMA journal_mode = WAL;
    CREATE TABLE IF NOT EXISTS docs (name TEXT PRIMARY KEY, state BLOB NOT NULL, snapshot TEXT NOT NULL, updated TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS hidden (comment TEXT PRIMARY KEY, text TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS edits (comment TEXT NOT NULL, text TEXT NOT NULL, at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS ops (at TEXT NOT NULL, document TEXT NOT NULL, identity_id TEXT NOT NULL, name TEXT NOT NULL,
      role TEXT NOT NULL, op TEXT NOT NULL, thread TEXT, comment TEXT)`);
  const cols = (db.prepare('PRAGMA table_info(ops)').all() as Array<{ name: string }>).map((c) => c.name);
  if (!cols.includes('opid')) db.exec('ALTER TABLE ops ADD COLUMN opid TEXT; ALTER TABLE ops ADD COLUMN result TEXT');
  db.exec('CREATE UNIQUE INDEX IF NOT EXISTS ops_opid ON ops (identity_id, opid) WHERE opid IS NOT NULL');
  db.exec('CREATE TABLE IF NOT EXISTS anchors (id INTEGER PRIMARY KEY CHECK (id = 1), sha TEXT NOT NULL, map TEXT NOT NULL, report TEXT NOT NULL, at TEXT NOT NULL)');
  const peek = (c: string) => (db.prepare('SELECT text FROM hidden WHERE comment = ?').get(c) as { text: string } | undefined)?.text ?? null;
  const side: Side = {
    saveHidden: (c, t) => { db.prepare('INSERT OR REPLACE INTO hidden (comment, text) VALUES (?, ?)').run(c, t); },
    peekHidden: peek,
    takeHidden: (c) => { const t = peek(c); db.prepare('DELETE FROM hidden WHERE comment = ?').run(c); return t; },
    saveEdit: (c, t, at) => { db.prepare('INSERT INTO edits (comment, text, at) VALUES (?, ?, ?)').run(c, t, at); },
  };
  return {
    side,
    loadState(name) {
      const r = db.prepare('SELECT state FROM docs WHERE name = ?').get(name) as { state: Uint8Array } | undefined;
      return r ? new Uint8Array(r.state) : null;
    },
    saveState(name, state, snapshot) {
      db.prepare(`INSERT INTO docs (name, state, snapshot, updated) VALUES (?, ?, ?, ?)
                  ON CONFLICT (name) DO UPDATE SET state = excluded.state, snapshot = excluded.snapshot, updated = excluded.updated`)
        .run(name, state, JSON.stringify(snapshot), new Date().toISOString());
    },
    logOp(document, who, op, result, opid) {
      db.prepare('INSERT INTO ops (at, document, identity_id, name, role, op, thread, comment, opid, result) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)')
        .run(new Date().toISOString(), document, who.id, who.guestName ?? who.name, who.role, op.op,
             result.thread ?? ('thread' in op ? op.thread : null), result.comment ?? ('comment' in op ? op.comment : null),
             opid ?? null, opid ? JSON.stringify({ ok: true, thread: result.thread, comment: result.comment }) : null);
    },
    findOp(identity, opid) {
      const r = db.prepare('SELECT result FROM ops WHERE identity_id = ? AND opid = ?').get(identity, opid) as { result: string } | undefined;
      return r ? JSON.parse(r.result) : null;
    },
    transaction(fn) {
      db.exec('BEGIN IMMEDIATE');
      try { const r = fn(); db.exec('COMMIT'); return r; } catch (e) { db.exec('ROLLBACK'); throw e; }
    },
    ops: () => db.prepare('SELECT at, document, identity_id, name, role, op, thread, comment FROM ops ORDER BY rowid').all()
      .map((r) => ({ ...(r as OpRow) })),
    edits: (c) => db.prepare('SELECT text, at FROM edits WHERE comment = ? ORDER BY rowid').all(c)
      .map((r) => ({ ...(r as { text: string; at: string }) })),
    exportAll(withHidden) {
      const out: Record<string, any> = {};
      for (const r of db.prepare('SELECT name, snapshot FROM docs ORDER BY name').all() as Array<{ name: string; snapshot: string }>) {
        const threads = JSON.parse(r.snapshot);
        if (withHidden)
          for (const t of Object.values<any>(threads))
            for (const c of t.comments ?? []) if (!('text' in c)) { const h = peek(c.id); if (h !== null) c.text = h; }
        out[r.name] = threads;
      }
      return out;
    },
    docNames: () => (db.prepare('SELECT name FROM docs ORDER BY name').all() as Array<{ name: string }>).map((r) => r.name),
    lastAnchors() {
      const r = db.prepare('SELECT sha, map FROM anchors WHERE id = 1').get() as { sha: string; map: string } | undefined;
      return r ? { sha: r.sha, map: JSON.parse(r.map) } : null;
    },
    saveAnchors(sha, map, report, at) {
      db.prepare(`INSERT INTO anchors (id, sha, map, report, at) VALUES (1, ?, ?, ?, ?)
                  ON CONFLICT (id) DO UPDATE SET sha = excluded.sha, map = excluded.map, report = excluded.report, at = excluded.at`)
        .run(sha, JSON.stringify(map), JSON.stringify(report), at);
    },
    lastReport() {
      const r = db.prepare('SELECT report FROM anchors WHERE id = 1').get() as { report: string } | undefined;
      return r ? JSON.parse(r.report) : null;
    },
    close: () => db.close(),
  };
}
