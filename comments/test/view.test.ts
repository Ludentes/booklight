// The client's pure part (comments plan, Task 4): how a page's threads are grouped in the drawer, and author labels.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { authorLabel, badgeCounts, commentCount, draftKey, groupThreads, isChanged, type ThreadJson } from '../client/view.ts';

const th = (key: string, extra: Partial<ThreadJson> = {}): ThreadJson => ({
  anchor: { kind: key === 'page' ? 'page' : 'element', key, label: key.toUpperCase() },
  comments: [{ id: `c-${key}`, author: { id: 'inv-1', name: 'Anna', role: 'member' }, at: '2026-11-28T10:00:00Z', text: 'x' }],
  ...extra,
});

test('groupThreads: general first, open in page order, resolved apart, test_orphans_listed', () => {
  const g = groupThreads({
    t1: th('p3-2'), t2: th('page'), t3: th('p3-1'), t4: th('gone'),
    t5: th('p3-1', { resolved: { by: { id: 'inv-1', name: 'Anna' }, at: 'x' } }),
  }, ['p3-1', 'p3-2']);
  assert.equal(g.general?.id, 't2');
  assert.deepEqual(g.open.map((t) => t.id), ['t3', 't1']);
  assert.deepEqual(g.resolved.map((t) => t.id), ['t5']);
  assert.deepEqual(g.orphans.map((t) => t.id), ['t4']);
  assert.equal(g.orphans[0].anchor.label, 'GONE');
});
test('a resolved general thread is under resolved; no general is null', () => {
  const g = groupThreads({ t1: th('page', { resolved: { by: { id: 'i', name: 'A' }, at: 'x' } }) }, []);
  assert.equal(g.general, null); assert.deepEqual(g.resolved.map((t) => t.id), ['t1']);
});
test('a resolved thread whose anchor is gone is an orphan, not lost', () => {
  const g = groupThreads({ t1: th('gone', { resolved: { by: { id: 'i', name: 'A' }, at: 'x' } }) }, ['p3-1']);
  assert.deepEqual(g.orphans.map((t) => t.id), ['t1']); assert.deepEqual(g.resolved, []);
});
test('authorLabel', () => {
  assert.equal(authorLabel({ id: 'inv-1', name: 'Anna', role: 'member' }, 'guest'), 'Anna');
  assert.equal(authorLabel({ id: 'guest-x', name: 'Kim', role: 'guest' }, 'guest'), 'Kim (guest)');
});
test('commentCount counts the comments of open threads, hidden ones included', () => {
  const hidden = { id: 'h', author: { id: 'g', name: 'K', role: 'guest' as const }, at: 'x', hidden_by: { id: 'g', name: 'K' }, hidden_at: 'x' };
  assert.equal(commentCount({ a: th('p3-1'), b: { ...th('p3-2'), comments: [...th('p3-2').comments, hidden] },
                              c: th('p3-3', { resolved: { by: { id: 'i', name: 'A' }, at: 'x' } }) }), 3);
});
test('pageName', async () => {
  const { pageName, DOC_NAME } = await import('../client/view.ts');
  assert.equal(pageName('/book/', '/book/'), 'index');
  assert.equal(pageName('/book/index.html', '/book/'), 'index');
  assert.equal(pageName('/book/processes/3/', '/book/'), 'processes/3');
  assert.equal(pageName('/book/schemes/kitchen-layout/index.html', '/book/'), 'schemes/kitchen-layout');
  assert.equal(DOC_NAME.test(pageName('/book/%E9t%E9/', '/book/')), false);   // malformed escapes never reach the server
});

// comments updates plan, Task 5: what changed since a comment, and threads that met on one anchor
test('isChanged: only when both prints exist and differ', () => {
  const c = th('k-a').comments[0];
  assert.equal(isChanged({ ...c, fp: 'a'.repeat(12) }, 'b'.repeat(12)), true);
  assert.equal(isChanged({ ...c, fp: 'a'.repeat(12) }, 'a'.repeat(12)), false);
  assert.equal(isChanged(c, 'b'.repeat(12)), false);   // written before prints existed
  assert.equal(isChanged({ ...c, fp: 'a'.repeat(12) }, undefined), false);   // the anchor is not on this page
});
test('groupThreads: a page thread that came from a removed page is listed apart, a second general one is open', () => {
  const g = groupThreads({ t1: th('page'), t2: th('page', { from: 'schemes/gone' }), t3: th('page') }, []);
  assert.equal(g.general?.id, 't1');
  assert.deepEqual(g.orphans.map((t) => t.id), ['t2']);
  assert.deepEqual(g.open.map((t) => t.id), ['t3']);
});
test('badgeCounts: one count per anchor, open threads summed', () => {
  const two = th('k-a', { comments: [...th('k-a').comments, ...th('k-a').comments] });
  const m = badgeCounts({ t1: th('k-a'), t2: two, t3: th('k-b', { resolved: { by: { id: 'x', name: 'x' }, at: 'x' } }), t4: th('page') });
  assert.deepEqual([...m], [['k-a', 3]]);
});

// final review F2, F4
test('draftKey: a reply draft belongs to its thread, a new thread draft to its anchor (F2)', () => {
  assert.equal(draftKey({ id: 't1', ...th('k-a') }, 'k-a'), 'reply:t1');
  assert.notEqual(draftKey({ id: 't1', ...th('k-a') }, 'k-a'), draftKey({ id: 't2', ...th('k-a') }, 'k-a'));
  assert.equal(draftKey(null, 'k-a'), 'new:k-a');
});
test('a thread from a removed page is an orphan even when its key is on this page, and has no badge here (F4)', () => {
  const t = { t1: th('k-a', { from: 'schemes/old' }), t2: th('k-a') };
  assert.deepEqual(groupThreads(t, ['k-a']).orphans.map((x) => x.id), ['t1']);
  assert.deepEqual([...badgeCounts(t)], [['k-a', 1]]);
});
