// Re-anchoring threads from one anchor map to the next (comments updates plan, Task 3; design, *When the book changes*).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import * as Y from 'yjs';
import { migrate, planMigration, type AnchorMap } from '../src/migrate.ts';
import { applyOp, threadsJson, type Actor } from '../src/model.ts';
import { openCommentsStore } from '../src/store.ts';

const h = (c: string) => c.repeat(12);   // a print: 'aaaaaaaaaaaa'
type Pages = AnchorMap['pages'];
const map = (pages: Pages, moves: AnchorMap['moves'] = []): AnchorMap => ({ version: 1, pages, moves });
const at = (fp: string, lp = fp) => ({ fp: h(fp), lp: h(lp) });
const th = (key: string, fps: Array<string | undefined> = [undefined], extra: Record<string, unknown> = {}) => ({
  anchor: key === 'page' ? { kind: 'page', key: 'page', label: 'Page' } : { kind: 'element', key, label: `label ${key}` },
  comments: fps.map((fp, i) => ({ id: `c${i}`, text: 'x', ...(fp ? { fp: h(fp) } : {}) })),
  ...extra,
});
const moves = (r: ReturnType<typeof planMigration>) => r.moved.map((m) => `${m.thread}:${m.from.page}#${m.from.key}>${m.to.page}#${m.to.key}:${m.why}`).sort();

test('test_insert_shifts_block', () => {
  const prev = map({ 'processes/3': { 'p3-3': at('c'), 'p3-4': at('x'), 'p3-5': at('z') } });
  const next = map({ 'processes/3': { 'p3-3': at('c'), 'p3-4': at('n'), 'p3-5': at('x'), 'p3-6': at('z') } });
  const r = planMigration(prev, next, { 'processes/3': { t0: th('p3-3'), t1: th('p3-4'), t2: th('p3-5') } });
  assert.deepEqual(moves(r), ['t1:processes/3#p3-4>processes/3#p3-5:fp', 't2:processes/3#p3-5>processes/3#p3-6:fp']);
  assert.deepEqual([r.orphaned, r.ambiguous], [[], []]);
});
test('test_key_renamed_same_content', () => {
  const r = planMigration(map({ 'schemes/k': { 'k-old': at('a') } }), map({ 'schemes/k': { 'k-new': at('a') } }),
                          { 'schemes/k': { t: th('k-old') } });
  assert.deepEqual(moves(r), ['t:schemes/k#k-old>schemes/k#k-new:fp']);
});
test('test_page_renamed: element threads by print, the page thread follows', () => {
  const r = planMigration(map({ 'schemes/old': { 'k-a': at('a'), 'k-b': at('b') } }),
                          map({ 'schemes/new': { 'k-a': at('a'), 'k-b': at('b') } }),
                          { 'schemes/old': { t: th('k-a'), g: th('page') } });
  assert.deepEqual(moves(r), ['g:schemes/old#page>schemes/new#page:page-follows', 't:schemes/old#k-a>schemes/new#k-a:fp']);
});
test('test_box_removed_is_orphan', () => {
  const r = planMigration(map({ 'schemes/k': { 'k-a': at('a'), 'k-b': at('b') } }), map({ 'schemes/k': { 'k-b': at('b') } }),
                          { 'schemes/k': { t: th('k-a') } });
  assert.deepEqual([r.moved, r.orphaned], [[], [{ thread: 't', at: { page: 'schemes/k', key: 'k-a' } }]]);
});
test('test_page_gone_to_index', () => {
  const r = planMigration(map({ index: {}, 'schemes/gone': { 'k-a': at('a') } }), map({ index: {} }),
                          { 'schemes/gone': { t: th('k-a'), g: th('page') } });
  assert.deepEqual(moves(r), ['g:schemes/gone#page>index#page:page-gone', 't:schemes/gone#k-a>index#k-a:page-gone']);
});
test('test_move_line: a key line and a page line', () => {
  const prev = map({ 'schemes/k': { 'k-a': at('a') }, 'schemes/old': { 'k-z': at('z') } });
  const next = map({ 'schemes/k': { 'k-b': at('b') }, 'schemes/new': { 'k-y': at('y') } }, [
    { from: { page: 'schemes/k', key: 'k-a' }, to: { page: 'schemes/k', key: 'k-b' } },
    { from: { page: 'schemes/old' }, to: { page: 'schemes/new' } }]);
  const r = planMigration(prev, next, { 'schemes/k': { t: th('k-a') }, 'schemes/old': { u: th('k-z'), g: th('page') } });
  assert.deepEqual(moves(r), ['g:schemes/old#page>schemes/new#page:line', 't:schemes/k#k-a>schemes/k#k-b:line',
                              'u:schemes/old#k-z>schemes/new#k-z:line']);
});
test('test_reused_key_keeps_threads: an old line does not empty a key that exists again', () => {
  const next = map({ 'schemes/k': { 'k-a': at('n'), 'k-b': at('b') } }, [{ from: { page: 'schemes/k', key: 'k-a' }, to: { page: 'schemes/k', key: 'k-b' } }]);
  const r = planMigration(map({ 'schemes/k': { 'k-a': at('n'), 'k-b': at('b') } }), next, { 'schemes/k': { t: th('k-a') } });
  assert.deepEqual(r.moved, []);
});
test('test_equal_prints_ambiguous', () => {
  const r = planMigration(map({ 'processes/1': { 'p1-1': at('s') } }), map({ 'processes/1': { 'p1-2': at('s'), 'p1-3': at('s') } }),
                          { 'processes/1': { t: th('p1-1') } });
  assert.deepEqual(r.moved, []);
  assert.deepEqual(r.ambiguous, [{ thread: 't', at: { page: 'processes/1', key: 'p1-1' },
    candidates: [{ page: 'processes/1', key: 'p1-2' }, { page: 'processes/1', key: 'p1-3' }] }]);
});
test('test_no_previous_map_uses_comment_fp (newest with one; label prints unused)', () => {
  const next = map({ 'processes/3': { 'p3-4': at('n', 'q'), 'p3-5': at('x', 'q') } });
  const r = planMigration(null, next, { 'processes/3': { t: th('p3-4', ['x', undefined]), u: th('p3-5', [undefined]) } });
  assert.deepEqual(moves(r), ['t:processes/3#p3-4>processes/3#p3-5:fp']);
});
test('test_lp_fallback: renumbered and its prose edited', () => {
  const r = planMigration(map({ 'processes/3': { 'p3-4': at('x', 'l') } }), map({ 'processes/3': { 'p3-4': at('n', 'm'), 'p3-5': at('y', 'l') } }),
                          { 'processes/3': { t: th('p3-4') } });
  assert.deepEqual(moves(r), ['t:processes/3#p3-4>processes/3#p3-5:lp']);
});
test('a step edited in place stays (its label print is still its own)', () => {
  const r = planMigration(map({ 'processes/3': { 'p3-4': at('x', 'l') } }), map({ 'processes/3': { 'p3-4': at('y', 'l') } }),
                          { 'processes/3': { t: th('p3-4') } });
  assert.deepEqual([r.moved, r.orphaned, r.ambiguous], [[], [], []]);
});

// migrate: on a real store
const ANNA: Actor = { id: 'inv-1', name: 'Anna', role: 'member' };
const BOSS: Actor = { id: 'inv-2', name: 'Boss', role: 'admin' };
function seeded() {
  const store = openCommentsStore(join(mkdtempSync(join(tmpdir(), 'booklight-migrate-')), 'c.db'));
  const doc = new Y.Doc();
  const a = applyOp(doc, { op: 'add', anchor: { kind: 'element', key: 'k-a', label: 'A' }, text: 'moves along' }, ANNA, store.side, 'now') as any;
  const b = applyOp(doc, { op: 'reply', thread: a.thread, text: 'hide me' }, ANNA, store.side, 'now') as any;
  applyOp(doc, { op: 'hide', thread: a.thread, comment: b.comment }, BOSS, store.side, 'now');
  store.saveState('schemes/old', Y.encodeStateAsUpdate(doc), threadsJson(doc));
  return { store, thread: a.thread as string, hidden: b.comment as string };
}
const load = (store: ReturnType<typeof openCommentsStore>, name: string) => {
  const d = new Y.Doc(); const s = store.loadState(name); if (s) Y.applyUpdate(d, s); return d;
};
const bytes = (u: Uint8Array | null, t: string) => Buffer.from(u ?? new Uint8Array()).includes(Buffer.from(t));
const M1 = JSON.stringify(map({ 'schemes/old': { 'k-a': at('a') } }));
const M2 = JSON.stringify(map({ 'schemes/new': { 'k-a': at('a') } }));

test('test_hidden_survives_move', () => {
  const { store, thread, hidden } = seeded();
  migrate(store, M1, { now: 't1' });
  const r = migrate(store, M2, { now: 't2' });
  assert.equal(r.changed, true); assert.equal(r.report.moved.length, 1);
  assert.equal(thread in threadsJson(load(store, 'schemes/old')), false);
  const moved = threadsJson(load(store, 'schemes/new'))[thread] as any;
  assert.deepEqual(moved.anchor, { kind: 'element', key: 'k-a', label: 'A' });
  assert.deepEqual(moved.moved_from, { page: 'schemes/old', key: 'k-a' });
  assert.equal(moved.comments.length, 2); assert.equal('text' in moved.comments[1], false);
  assert.equal(bytes(store.loadState('schemes/old'), 'moves along'), false);   // gone from the old page's state too
  for (const n of ['schemes/old', 'schemes/new']) assert.equal(bytes(store.loadState(n), 'hide me'), false);
  const doc = load(store, 'schemes/new');
  assert.equal((applyOp(doc, { op: 'unhide', thread, comment: hidden }, BOSS, store.side, 'now') as any).ok, true);
  assert.equal((threadsJson(doc)[thread] as any).comments[1].text, 'hide me');
  assert.deepEqual(store.ops().filter((o) => o.op === 'move').map((o) => [o.identity_id, o.thread, o.document]), [['system', thread, 'schemes/new']]);
  assert.deepEqual(store.lastReport(), r.report);
});
test('test_same_map_twice_moves_nothing', () => {
  const { store } = seeded();
  migrate(store, M1, { now: 't1' });
  migrate(store, M2, { now: 't2' });
  const n = store.ops().length;
  const again = migrate(store, M2, { now: 't3' });
  assert.equal(again.changed, false); assert.deepEqual(again.report, { moved: [], orphaned: [], ambiguous: [] });
  assert.equal(store.ops().length, n);
});
test('test_dry_run_writes_nothing', () => {
  const { store, thread } = seeded();
  migrate(store, M1, { now: 't1' });
  const before = store.loadState('schemes/old');
  const r = migrate(store, M2, { now: 't2', dryRun: true });
  assert.equal(r.report.moved[0].thread, thread);
  assert.deepEqual(store.loadState('schemes/old'), before);
  assert.equal(store.loadState('schemes/new'), null);
  assert.equal(migrate(store, M2, { now: 't3' }).report.moved.length, 1);   // the dry run did not record the map
});
test('test_same_page_first: a print also found on another page is matched on its own page', () => {
  const r = planMigration(map({ 'schemes/a': { 'k-old': at('s') }, 'schemes/b': { 'k-stove': at('s') } }),
                          map({ 'schemes/a': { 'k-new': at('s') }, 'schemes/b': { 'k-stove': at('s') } }),
                          { 'schemes/a': { t: th('k-old') } });
  assert.deepEqual(moves(r), ['t:schemes/a#k-old>schemes/a#k-new:fp']);
});

// final review F3: threads that went to the index when their page was removed
const IMM = { from: 'schemes/old' };
test('test_page_restored_threads_go_back (F3)', () => {
  const r = planMigration(map({ index: {} }), map({ index: {}, 'schemes/old': { 'k-a': at('a') } }),
                          { index: { g: th('page', [undefined], IMM), t: th('k-a', ['a'], IMM) } });
  assert.deepEqual(moves(r), ['g:index#page>schemes/old#page:page-follows', 't:index#k-a>schemes/old#k-a:fp']);
});
test('test_line_from_origin_moves_immigrants (F3)', () => {
  const next = map({ index: {}, 'schemes/new': { 'k-a': at('b') } }, [{ from: { page: 'schemes/old' }, to: { page: 'schemes/new' } }]);
  const r = planMigration(map({ index: {} }), next, { index: { g: th('page', [undefined], IMM), t: th('k-a', [undefined], IMM) } });
  assert.deepEqual(moves(r), ['g:index#page>schemes/new#page:line', 't:index#k-a>schemes/new#k-a:line']);
});
test('test_immigrant_ignores_an_index_key_of_the_same_name (F4)', () => {
  const r = planMigration(map({ index: { 'k-a': at('z') } }), map({ index: { 'k-a': at('z') } }),
                          { index: { t: th('k-a', ['a'], IMM) } });
  assert.deepEqual([r.moved, r.orphaned], [[], [{ thread: 't', at: { page: 'index', key: 'k-a' } }]]);
});
test('test_moved_back_loses_from (F3, on a real store)', () => {
  const { store, thread } = seeded();
  migrate(store, M1, { now: 't1' });
  migrate(store, JSON.stringify(map({ index: {} })), { now: 't2' });
  assert.equal((threadsJson(load(store, 'index'))[thread] as any).from, 'schemes/old');
  migrate(store, M1, { now: 't3' });
  const back = threadsJson(load(store, 'schemes/old'))[thread] as any;
  assert.ok(back, 'moved back'); assert.equal('from' in back, false);
  assert.equal(thread in threadsJson(load(store, 'index')), false);
});
