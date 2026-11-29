// Storage, the op log and the export (comments plan, Task 2).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import * as Y from 'yjs';
import { applyOp, threadsJson, type Actor } from '../src/model.ts';
import { openCommentsStore } from '../src/store.ts';
import { run } from '../src/cli.ts';

const tmpDb = () => join(mkdtempSync(join(tmpdir(), 'booklight-comments-')), 'comments.db');
const ANNA: Actor = { id: 'inv-1', name: 'Anna', role: 'member' };
const KIM: Actor = { id: 'guest-k', name: 'guest', role: 'guest' };
const NOW = '2026-11-28T10:00:00.000Z';

// One page with a member comment and a guest comment the guest then hid, saved as the server would save it.
function seeded(path = tmpDb()) {
  const store = openCommentsStore(path);
  const doc = new Y.Doc();
  const a = applyOp(doc, { op: 'add', anchor: { kind: 'element', key: 'p3-1', label: 'Step 1' }, text: 'visible' }, ANNA, store.side, NOW) as any;
  const k = applyOp(doc, { op: 'reply', thread: a.thread, text: 'secret phone', name: 'Kim' }, KIM, store.side, NOW) as any;
  applyOp(doc, { op: 'hide', thread: a.thread, comment: k.comment }, KIM, store.side, NOW);
  store.saveState('processes/3', Y.encodeStateAsUpdate(doc), threadsJson(doc));
  return { store, doc, path, thread: a.thread as string, hidden: k.comment as string };
}

test('state round trip; a missing document is null', () => {
  const s = seeded();
  assert.deepEqual(s.store.loadState('processes/3'), Y.encodeStateAsUpdate(s.doc));
  assert.equal(s.store.loadState('nope'), null);
  s.store.close();
});
test('the op log carries who, never the text', () => {
  const store = openCommentsStore(tmpDb());
  store.logOp('processes/3', { ...KIM, guestName: 'Kim' }, { op: 'reply', thread: 't1', text: 'secret phone', name: 'Kim' },
              { thread: 't1', comment: 'c1' });
  const rows = store.ops();
  assert.equal(rows.length, 1);
  const { at, ...rest } = rows[0];
  assert.match(at, /^\d{4}-\d\d-\d\dT/);
  assert.deepEqual(rest, { document: 'processes/3', identity_id: 'guest-k', name: 'Kim', role: 'guest', op: 'reply',
                           thread: 't1', comment: 'c1' });
  assert.ok(!JSON.stringify(rows).includes('secret'));
  store.close();
});
test('export leaves hidden text out; --with-hidden puts it back', () => {
  const s = seeded();
  const plain = s.store.exportAll(false) as any;
  const c = plain['processes/3'][s.thread].comments;
  assert.equal(c[0].text, 'visible'); assert.equal('text' in c[1], false);
  assert.ok(!JSON.stringify(plain).includes('secret phone'));
  const full = s.store.exportAll(true) as any;
  assert.equal(full['processes/3'][s.thread].comments[1].text, 'secret phone');
  assert.deepEqual(full['processes/3'][s.thread].comments[1].hidden_by, { id: 'guest-k', name: 'Kim' });
  s.store.close();
});
test('takeHidden removes the row', () => {
  const s = seeded();
  assert.equal(s.store.side.peekHidden(s.hidden), 'secret phone');
  assert.equal(s.store.side.takeHidden(s.hidden), 'secret phone');
  assert.equal(s.store.side.takeHidden(s.hidden), null);
  s.store.close();
});
test('earlier wordings are kept on the server', () => {
  const store = openCommentsStore(tmpDb());
  store.side.saveEdit('c1', 'old', NOW);
  assert.deepEqual(store.edits('c1'), [{ text: 'old', at: NOW }]);
  store.close();
});
test('booklight-comments export', () => {
  const s = seeded(); s.store.close();
  const outs: string[] = [], errs: string[] = [];
  assert.equal(run(['export'], { BOOKLIGHT_COMMENTS_DB: s.path }, (x) => outs.push(x), (x) => errs.push(x)), 0);
  assert.equal(run(['export', '--with-hidden'], { BOOKLIGHT_COMMENTS_DB: s.path }, (x) => outs.push(x), (x) => errs.push(x)), 0);
  const [plain, full] = outs.map((x) => JSON.parse(x));
  assert.ok(!outs[0].includes('secret phone')); assert.ok(outs[1].includes('secret phone'));
  delete full['processes/3'][s.thread].comments[1].text;
  assert.deepEqual(full, plain);
  assert.equal(run([], { BOOKLIGHT_COMMENTS_DB: s.path }, () => {}, (x) => errs.push(x)), 2);
  assert.equal(run(['export'], {}, () => {}, (x) => errs.push(x)), 1);
  assert.match(errs.at(-1)!, /BOOKLIGHT_COMMENTS_DB/);
});

// comments updates plan, Task 4: the dry run and the last report
import { writeFileSync } from 'node:fs';
import { migrate } from '../src/migrate.ts';
const MAP = (key: string) => JSON.stringify({ version: 1, pages: { 'processes/3': { [key]: { fp: 'a'.repeat(12), lp: 'b'.repeat(12) } } }, moves: [] });
test('booklight-comments migrate --dry-run and migrations', () => {
  const s = seeded();
  migrate(s.store, MAP('p3-1'), { now: NOW });
  const before = s.store.loadState('processes/3'); s.store.close();
  const file = join(mkdtempSync(join(tmpdir(), 'booklight-map-')), 'comment-anchors.json');
  writeFileSync(file, MAP('p3-2'));
  const env = { BOOKLIGHT_COMMENTS_DB: s.path };
  const outs: string[] = [], errs: string[] = [];
  assert.equal(run(['migrate', '--dry-run', file], env, (x) => outs.push(x), (x) => errs.push(x)), 0, errs.join('\n'));
  const r = JSON.parse(outs[0]);
  assert.deepEqual(r.moved.map((m: any) => [m.thread, m.from.key, m.to.key, m.why]), [[s.thread, 'p3-1', 'p3-2', 'fp']]);
  const again = openCommentsStore(s.path);
  assert.deepEqual(again.loadState('processes/3'), before); again.close();
  assert.equal(run(['migrations'], env, (x) => outs.push(x), (x) => errs.push(x)), 0);
  assert.deepEqual(JSON.parse(outs[1]), { moved: [], orphaned: [], ambiguous: [] });   // the first map moved nothing
  assert.equal(run(['migrate', file], env, () => {}, (x) => errs.push(x)), 2);   // moves happen at start only
  assert.equal(run(['migrate', '--dry-run', file + '.missing'], env, () => {}, (x) => errs.push(x)), 1);
  assert.match(errs.at(-1)!, /comment-anchors\.json\.missing/);
});
