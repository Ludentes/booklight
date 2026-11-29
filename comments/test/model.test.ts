// The op model (comments plan, Task 1): every write a reader can make, checked and applied to a page's Y.Doc.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as Y from 'yjs';
import { applyOp, parseOp, threadsJson, type Actor, type Op, type Side } from '../src/model.ts';

const MEMBER: Actor = { id: 'inv-1', name: 'Anna', role: 'member' };
const ADMIN: Actor = { id: 'inv-2', name: 'Boss', role: 'admin' };
const GUEST_A: Actor = { id: 'guest-aaa', name: 'guest', role: 'guest' };
const GUEST_B: Actor = { id: 'guest-bbb', name: 'guest', role: 'guest' };
const NOW = '2026-11-28T10:00:00.000Z';
const BOX = { kind: 'element' as const, key: 'k-pass', label: 'Pass to the hall' };

function memSide(): Side & { hidden: Map<string, string>; edits: Array<[string, string, string]> } {
  const hidden = new Map<string, string>(), edits: Array<[string, string, string]> = [];
  return {
    hidden, edits,
    saveHidden: (c, t) => { hidden.set(c, t); },
    takeHidden: (c) => { const t = hidden.get(c) ?? null; hidden.delete(c); return t; },
    peekHidden: (c) => hidden.get(c) ?? null,
    saveEdit: (c, t, at) => { edits.push([c, t, at]); },
  };
}
function setup() {
  const doc = new Y.Doc(), side = memSide();
  const run = (op: Op, who: Actor) => applyOp(doc, op, who, side, NOW);
  const threads = () => threadsJson(doc) as Record<string, any>;
  return { doc, side, run, threads };
}
const ok = (r: ReturnType<typeof applyOp>) => { assert.equal(r.ok, true, JSON.stringify(r)); return r as any; };

test('add makes a thread with the author from the actor', () => {
  const s = setup();
  const r = ok(s.run({ op: 'add', anchor: BOX, text: 'Check the pass width' }, MEMBER));
  const t = s.threads()[r.thread];
  assert.deepEqual(t.anchor, BOX);
  assert.equal(t.comments.length, 1);
  assert.deepEqual(t.comments[0], { id: r.comment, author: { id: 'inv-1', name: 'Anna', role: 'member' }, at: NOW,
                                    text: 'Check the pass width' });
  assert.match(r.thread, /^[A-Za-z0-9_-]{22}$/); assert.match(r.comment, /^[A-Za-z0-9_-]{22}$/);
});
test('a guest is named by the op, identified by the actor; a member name field is ignored', () => {
  const s = setup();
  const g = ok(s.run({ op: 'add', anchor: BOX, text: 'hi', name: ' Kim ' }, GUEST_A));
  assert.deepEqual(s.threads()[g.thread].comments[0].author, { id: 'guest-aaa', name: 'Kim', role: 'guest' });
  const m = ok(s.run({ op: 'reply', thread: g.thread, text: 'yo', name: 'Fake' }, MEMBER));
  assert.equal(s.threads()[g.thread].comments[1].author.name, 'Anna'); assert.ok(m.comment);
});
test('test_second_add_on_anchor_appends; a resolved anchor gets a new thread', () => {
  const s = setup();
  const a = ok(s.run({ op: 'add', anchor: BOX, text: 'one' }, MEMBER));
  const b = ok(s.run({ op: 'add', anchor: BOX, text: 'two' }, ADMIN));
  assert.equal(b.thread, a.thread); assert.equal(s.threads()[a.thread].comments.length, 2);
  ok(s.run({ op: 'resolve', thread: a.thread }, MEMBER));
  const c = ok(s.run({ op: 'add', anchor: BOX, text: 'three' }, MEMBER));
  assert.notEqual(c.thread, a.thread);
});
test('text rules', () => {
  const s = setup();
  for (const text of ['', '   ', 'x'.repeat(4001)])
    assert.deepEqual(s.run({ op: 'add', anchor: BOX, text }, MEMBER), { ok: false, error: 'bad-text' });
  ok(s.run({ op: 'add', anchor: BOX, text: 'x'.repeat(4000) }, MEMBER));
});
test('guest name rules', () => {
  const s = setup();
  for (const name of [undefined, '', '  ', 'n'.repeat(61)])
    assert.deepEqual(s.run({ op: 'add', anchor: BOX, text: 'hi', name }, GUEST_A), { ok: false, error: 'bad-name' });
  ok(s.run({ op: 'add', anchor: BOX, text: 'hi', name: 'n'.repeat(60) }, GUEST_A));
});
test('anchor rules', () => {
  const s = setup();
  const bad = [{ kind: 'page', key: 'k-pass', label: '' }, { kind: 'element', key: 'K pass', label: '' },
               { kind: 'element', key: '', label: '' }, { kind: 'element', key: 'a'.repeat(101), label: '' },
               { kind: 'box', key: 'k-pass', label: '' }];
  for (const anchor of bad)
    assert.deepEqual(s.run({ op: 'add', anchor: anchor as any, text: 'hi' }, MEMBER), { ok: false, error: 'bad-anchor' });
  const p = ok(s.run({ op: 'add', anchor: { kind: 'page', key: 'page', label: 'Cooking' }, text: 'hi' }, MEMBER));
  assert.equal(s.threads()[p.thread].anchor.key, 'page');
  const l = ok(s.run({ op: 'add', anchor: { kind: 'element', key: 'p3-1', label: 'L'.repeat(300) }, text: 'hi' }, MEMBER));
  assert.equal(s.threads()[l.thread].anchor.label.length, 200);
});
test('edit: the author only; the old wording leaves the document', () => {
  const s = setup();
  const g = ok(s.run({ op: 'add', anchor: BOX, text: 'first wording', name: 'Kim' }, GUEST_A));
  assert.deepEqual(s.run({ op: 'edit', thread: g.thread, comment: g.comment, text: 'x' }, GUEST_B), { ok: false, error: 'forbidden' });
  assert.deepEqual(s.run({ op: 'edit', thread: g.thread, comment: g.comment, text: 'x' }, ADMIN), { ok: false, error: 'forbidden' });
  ok(s.run({ op: 'edit', thread: g.thread, comment: g.comment, text: 'second wording' }, GUEST_A));
  const c = s.threads()[g.thread].comments[0];
  assert.equal(c.text, 'second wording'); assert.equal(c.edited_at, NOW);
  assert.deepEqual(s.side.edits, [[g.comment, 'first wording', NOW]]);
  assert.ok(!Buffer.from(Y.encodeStateAsUpdate(s.doc)).includes('first wording'));
});
test('hide removes the text from the document; unhide and show-hidden are admin-only', () => {
  const s = setup();
  const g = ok(s.run({ op: 'add', anchor: BOX, text: 'my phone is 555-0100', name: 'Kim' }, GUEST_A));
  const ref = { thread: g.thread, comment: g.comment };
  assert.deepEqual(s.run({ op: 'hide', ...ref }, MEMBER), { ok: false, error: 'forbidden' });
  ok(s.run({ op: 'hide', ...ref }, GUEST_A));
  const c = s.threads()[g.thread].comments[0];
  assert.equal('text' in c, false);
  assert.deepEqual(c.hidden_by, { id: 'guest-aaa', name: 'Kim' }); assert.equal(c.hidden_at, NOW);
  assert.ok(!Buffer.from(Y.encodeStateAsUpdate(s.doc)).includes('555-0100'));
  assert.deepEqual(s.run({ op: 'show-hidden', ...ref }, MEMBER), { ok: false, error: 'forbidden' });
  assert.deepEqual(s.run({ op: 'show-hidden', ...ref }, ADMIN), { ok: true, text: 'my phone is 555-0100' });
  assert.deepEqual(s.run({ op: 'unhide', ...ref }, GUEST_A), { ok: false, error: 'forbidden' });
  ok(s.run({ op: 'unhide', ...ref }, ADMIN));
  const back = s.threads()[g.thread].comments[0];
  assert.equal(back.text, 'my phone is 555-0100'); assert.equal('hidden_by' in back, false);
  ok(s.run({ op: 'hide', ...ref }, ADMIN));
  assert.deepEqual(s.threads()[g.thread].comments[0].hidden_by, { id: 'inv-2', name: 'Boss' });
});
test('resolve and reopen: members and admins', () => {
  const s = setup();
  const a = ok(s.run({ op: 'add', anchor: BOX, text: 'x' }, MEMBER));
  assert.deepEqual(s.run({ op: 'resolve', thread: a.thread }, GUEST_A), { ok: false, error: 'forbidden' });
  ok(s.run({ op: 'resolve', thread: a.thread }, ADMIN));
  assert.deepEqual(s.threads()[a.thread].resolved, { by: { id: 'inv-2', name: 'Boss' }, at: NOW });
  ok(s.run({ op: 'reopen', thread: a.thread }, MEMBER));
  assert.equal('resolved' in s.threads()[a.thread], false);
});
test('unknown thread and comment', () => {
  const s = setup();
  assert.deepEqual(s.run({ op: 'reply', thread: 'nope', text: 'x' }, MEMBER), { ok: false, error: 'no-thread' });
  const a = ok(s.run({ op: 'add', anchor: BOX, text: 'x' }, MEMBER));
  assert.deepEqual(s.run({ op: 'hide', thread: a.thread, comment: 'nope' }, ADMIN), { ok: false, error: 'no-comment' });
});
test('page-full at 2000 comments', () => {
  const s = setup();
  const a = ok(s.run({ op: 'add', anchor: BOX, text: 'x' }, MEMBER));
  for (let i = 1; i < 2000; i++) ok(s.run({ op: 'reply', thread: a.thread, text: 'x' }, MEMBER));
  assert.deepEqual(s.run({ op: 'reply', thread: a.thread, text: 'x' }, MEMBER), { ok: false, error: 'page-full' });
  assert.deepEqual(s.run({ op: 'add', anchor: { kind: 'element', key: 'p3-1', label: '' }, text: 'x' }, MEMBER),
                   { ok: false, error: 'page-full' });
});
test('parseOp', () => {
  assert.deepEqual(parseOp('{"rid":"r1","op":"reply","thread":"t","text":"hi"}'),
                   { rid: 'r1', op: { op: 'reply', thread: 't', text: 'hi' } });
  assert.deepEqual(parseOp('not json'), { error: 'bad-op' });
  assert.deepEqual(parseOp('{"rid":"r2","op":"delete-all"}'), { error: 'bad-op', rid: 'r2' });
  assert.deepEqual(parseOp('{"rid":"r3","op":"reply","text":"hi"}'), { error: 'bad-op', rid: 'r3' });
  assert.deepEqual(parseOp('{"rid":"r4","op":"add","anchor":"k","text":"hi"}'), { error: 'bad-op', rid: 'r4' });
  assert.deepEqual(parseOp('[1]'), { error: 'bad-op' });
});

// comments updates plan, Task 2: comments keep the print of the anchor they were written against
test('fp: add, reply and edit store it; a bad one is refused; none is no key', () => {
  const { run, threads } = setup();
  const a = ok(run({ op: 'add', anchor: BOX, text: 'one', fp: 'abcdef012345' } as Op, MEMBER));
  const b = ok(run({ op: 'reply', thread: a.thread, text: 'two', fp: '111111111111' } as Op, MEMBER));
  const c = ok(run({ op: 'reply', thread: a.thread, text: 'three' }, MEMBER));
  const cs = () => threads()[a.thread].comments as any[];
  assert.equal(cs()[0].fp, 'abcdef012345'); assert.equal(cs()[1].fp, '111111111111'); assert.equal('fp' in cs()[2], false);
  ok(run({ op: 'edit', thread: a.thread, comment: a.comment, text: 'one, again', fp: '222222222222' } as Op, MEMBER));
  assert.equal(cs()[0].fp, '222222222222');
  ok(run({ op: 'edit', thread: a.thread, comment: b.comment, text: 'two, again' }, MEMBER));
  assert.equal(cs()[1].fp, '111111111111');   // an edit without one keeps it
  assert.deepEqual(parseOp(JSON.stringify({ rid: 'r', op: 'add', anchor: BOX, text: 'x', fp: 'xyz' })), { error: 'bad-fp', rid: 'r' });   // F5
  assert.deepEqual(run({ op: 'add', anchor: BOX, text: 'x', fp: 'XYZ' } as Op, MEMBER), { ok: false, error: 'bad-fp' });
  void c;
});

// a content project's keys may be in its own script (Greek here: «δ4-1», «ε-τιμη»)
test('test_unicode_keys: lowercase letters of any script are keys; uppercase and spaces are not', () => {
  const { run, threads } = setup();
  const a = ok(run({ op: 'add', anchor: { kind: 'element', key: 'δ4-1', label: 'Δ4:1' }, text: 'ναι' }, MEMBER));
  assert.equal(threads()[a.thread].anchor.key, 'δ4-1');
  ok(run({ op: 'add', anchor: { kind: 'element', key: 'ε-τιμη', label: 'Τιμη' }, text: 'ναι' }, MEMBER));
  for (const key of ['Δ4-1', 'δ4 1', '-δ4'])
    assert.deepEqual(run({ op: 'add', anchor: { kind: 'element', key, label: 'x' }, text: 'x' }, MEMBER), { ok: false, error: 'bad-anchor' }, key);
});
