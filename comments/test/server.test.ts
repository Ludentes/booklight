// The comments server (comments plan, Task 3): auth endpoints, the client bundle and the websocket on one port;
// browsers read, ops write. Two real providers against a real server.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { HocuspocusProvider } from '@hocuspocus/provider';
import { loadConfig } from '../../auth/src/config.ts';
import { openStore, type Store } from '../../auth/src/store.ts';
import { baseEnv } from '../../auth/test/helpers.ts';
import { openCommentsStore, type CommentsStore } from '../src/store.ts';
import { createCommentsServer } from '../src/server.ts';

const tmp = () => mkdtempSync(join(tmpdir(), 'booklight-comments-srv-'));
const BOX = { kind: 'element', key: 'p3-1', label: 'Step 1' };

async function start(dir = tmp(), o: { wrap?: (c: CommentsStore) => CommentsStore; recheckMs?: number } = {}) {
  const config = loadConfig(baseEnv({ BOOKLIGHT_AUTH_DB: join(dir, 'auth.db'), BOOKLIGHT_AUTH_LISTEN: '127.0.0.1:0' }));
  const auth = openStore(config.db), real = openCommentsStore(join(dir, 'comments.db'));
  const comments = o.wrap ? o.wrap(real) : real;
  const server = createCommentsServer(config, auth, comments, { clientJs: 'export const start = () => 1;\n', recheckMs: o.recheckMs });
  await server.listen();
  const http = `http://127.0.0.1:${server.address.port}`;
  const readers = new Set<HocuspocusProvider>();   // every provider, so a failing test still exits
  const close = async () => { for (const p of readers) p.destroy(); await server.destroy(); auth.close(); comments.close(); };
  return { readers, dir, config, auth, comments, server, http, ws: http.replace('http', 'ws') + '/book/_comments', close };
}
type S = Awaited<ReturnType<typeof start>>;

// A session value, made the way a reader gets one: redeem an invite through the server.
async function session(s: S, inv: { kind: 'personal' | 'guest'; name?: string; role?: 'member' | 'admin' }) {
  const { invite, token } = s.auth.createInvite(inv);
  const r = await fetch(`${s.http}/book/_auth/redeem?t=${token}`, { redirect: 'manual' });
  return { id: invite.id, value: r.headers.get('set-cookie')!.split(';')[0].split('=')[1] };
}

type Reader = { p: HocuspocusProvider; op: (o: object) => Promise<any>; threads: () => Record<string, any> };
function connect(s: S, token: string, name = 'processes/3'): Promise<Reader> {
  return new Promise((resolve, reject) => {
    const waiting = new Map<string, (v: any) => void>();
    let n = 0;
    const p: HocuspocusProvider = new HocuspocusProvider({
      url: s.ws, name, token,
      onStateless: ({ payload }) => { const m = JSON.parse(payload); waiting.get(m.rid)?.(m); waiting.delete(m.rid); },
      onSynced: () => resolve({
        p,
        op: (o) => new Promise((r) => { const rid = `r${++n}`; waiting.set(rid, r); p.sendStateless(JSON.stringify({ rid, ...o })); }),
        threads: () => p.document.getMap('threads').toJSON(),
      }),
      onAuthenticationFailed: ({ reason }) => { p.destroy(); reject(new Error(`auth failed: ${reason}`)); },
    });
    s.readers.add(p);
  });
}
const until = async (cond: () => boolean, ms = 3000) => {
  for (let t = 0; t < ms; t += 20) { if (cond()) return; await new Promise((r) => setTimeout(r, 20)); }
  assert.fail('timed out');
};

test('test_readonly_connection_can_send_stateless', async () => {
  const s = await start();
  try {
    const a = await connect(s, (await session(s, { kind: 'personal', name: 'Anna' })).value);
    const r = await a.op({ op: 'add', anchor: BOX, text: 'hello' });
    assert.equal(r.ok, true, JSON.stringify(r)); assert.ok(r.thread); assert.ok(r.comment);
    a.p.destroy();
  } finally { await s.close(); }
});
test('an op reaches the other reader; test_concurrent_adds_one_thread', async () => {
  const s = await start();
  try {
    const a = await connect(s, (await session(s, { kind: 'personal', name: 'Anna' })).value);
    const k = await connect(s, (await session(s, { kind: 'guest' })).value);
    const [r1, r2] = await Promise.all([a.op({ op: 'add', anchor: BOX, text: 'one' }),
                                        k.op({ op: 'add', anchor: BOX, text: 'two', name: 'Kim' })]);
    assert.equal(r1.thread, r2.thread);
    await until(() => a.threads()[r1.thread]?.comments.length === 2 && k.threads()[r1.thread]?.comments.length === 2);
    const authors = k.threads()[r1.thread].comments.map((c: any) => c.author.name).sort();
    assert.deepEqual(authors, ['Anna', 'Kim']);
    a.p.destroy(); k.p.destroy();
  } finally { await s.close(); }
});
test("a reader's own Yjs write reaches nobody and is not stored", async () => {
  const s = await start();
  try {
    const a = await connect(s, (await session(s, { kind: 'personal', name: 'Anna' })).value);
    const b = await connect(s, (await session(s, { kind: 'personal', name: 'Bo' })).value);
    a.p.document.getMap('threads').set('forged', { anchor: BOX, comments: [] } as any);
    await b.op({ op: 'add', anchor: { kind: 'page', key: 'page', label: 'P3' }, text: 'after' });   // a sync barrier
    await until(() => Object.keys(b.threads()).length === 1);
    assert.equal('forged' in b.threads(), false);
    assert.ok(!JSON.stringify(s.comments.exportAll(true)).includes('forged'));
    a.p.destroy(); b.p.destroy();
  } finally { await s.close(); }
});
test('no session, a bad document name, or another path is refused', async () => {
  const s = await start();
  try {
    await assert.rejects(connect(s, 'not-a-session'), /auth failed/);
    const good = (await session(s, { kind: 'personal', name: 'Anna' })).value;
    for (const name of ['../x', 'A', '', 'x'.repeat(201)]) await assert.rejects(connect(s, good, name), /auth failed/, name);
    const ok = await connect(s, good, 'index'); ok.p.destroy();
    for (const path of ['/book/other', '/elsewhere']) {
      const ws = new WebSocket(s.http.replace('http', 'ws') + path);
      const outcome = await new Promise((r) => { ws.onopen = () => r('open'); ws.onerror = () => r('error'); });
      assert.equal(outcome, 'error', path);
    }
    const evil = new WebSocket(s.ws, { headers: { origin: 'https://evil.example' } } as any);
    assert.equal(await new Promise((r) => { evil.onopen = () => r('open'); evil.onerror = () => r('error'); }), 'error');
  } finally { await s.close(); }
});
test('test_revoked_identity_op_refused; the 31st op in a minute is refused', async () => {
  const s = await start();
  try {
    const g = await session(s, { kind: 'guest' });
    const k = await connect(s, g.value);
    for (let i = 0; i < 30; i++) assert.equal((await k.op({ op: 'add', anchor: BOX, text: `n${i}`, name: 'Kim' })).ok, true, `op ${i}`);
    assert.deepEqual(await k.op({ op: 'add', anchor: BOX, text: 'x', name: 'Kim' }), { rid: 'r31', ok: false, error: 'rate' });
    const a = await connect(s, (await session(s, { kind: 'personal', name: 'Anna' })).value);
    const m = await session(s, { kind: 'personal', name: 'Mo' });
    const mo = await connect(s, m.value);
    s.auth.revoke(m.id);
    assert.deepEqual(await mo.op({ op: 'add', anchor: BOX, text: 'x' }), { rid: 'r1', ok: false, error: 'no-session' });
    assert.equal((await a.op({ op: 'add', anchor: BOX, text: 'still fine' })).ok, true);
    k.p.destroy(); a.p.destroy(); mo.p.destroy();
  } finally { await s.close(); }
});
test('test_restart_keeps_acknowledged_ops', async () => {
  const s = await start();
  const tok = (await session(s, { kind: 'personal', name: 'Anna' })).value;
  const a = await connect(s, tok);
  const r = await a.op({ op: 'add', anchor: BOX, text: 'kept' });
  assert.equal(r.ok, true);
  a.p.destroy();
  await s.close();
  const s2 = await start(s.dir);
  try {
    const b = await connect(s2, tok);
    assert.equal(b.threads()[r.thread].comments[0].text, 'kept');
    assert.equal(s2.comments.ops().at(-1)!.op, 'add');
    b.p.destroy();
  } finally { await s2.close(); }
});
test('auth endpoints and the client bundle on the same port', async () => {
  const s = await start();
  try {
    const tok = (await session(s, { kind: 'personal', name: 'Anna' })).value;
    const me = await fetch(`${s.http}/book/_auth/me`, { headers: { cookie: `booklight_session=${tok}` } });
    assert.deepEqual(await me.json(), { name: 'Anna', role: 'member', id: 'inv-1', comments: true });
    const js = await fetch(`${s.http}/book/_comments/client.js`);
    assert.equal(js.status, 200); assert.match(js.headers.get('content-type')!, /javascript/);
    assert.equal(js.headers.get('cache-control'), 'no-cache');
    const etag = js.headers.get('etag')!;
    assert.match(etag, /^"[0-9a-f]{16}"$/); assert.equal(await js.text(), 'export const start = () => 1;\n');
    assert.equal((await fetch(`${s.http}/book/_comments/client.js`, { headers: { 'if-none-match': etag } })).status, 304);
    assert.equal((await fetch(`${s.http}/book/elsewhere`)).status, 404);
    assert.equal((await fetch(`${s.http}/book/_comments`)).status, 404);
  } finally { await s.close(); }
});
test('main refuses to start without BOOKLIGHT_COMMENTS_DB, and starts with it', async () => {
  const { spawn, spawnSync } = await import('node:child_process');
  const main = new URL('../src/main.ts', import.meta.url).pathname;
  const env = { ...baseEnv({ BOOKLIGHT_AUTH_DB: join(tmp(), 'auth.db'), BOOKLIGHT_AUTH_LISTEN: '127.0.0.1:0' }), PATH: process.env.PATH ?? '' };
  const r = spawnSync(process.execPath, [main], { env, encoding: 'utf8', timeout: 10000 });
  assert.equal(r.status, 1); assert.match(r.stderr, /BOOKLIGHT_COMMENTS_DB/);
  const child = spawn(process.execPath, [main], { env: { ...env, BOOKLIGHT_COMMENTS_DB: join(tmp(), 'c.db') } });
  const line = await new Promise<string>((res) => child.stdout.on('data', (d) => res(String(d))));
  assert.match(line, /^booklight-comments: listening on 127\.0\.0\.1:\d+ base \/book\//);
  child.kill('SIGTERM');
  assert.equal(await new Promise((res) => child.on('exit', (code) => res(code))), 0);
});

// Final review fixes (docs/reviews/2026-11-28-comments/final-review.kimi.md)
test('F1: a frame over 256 KiB closes the socket; malformed messages count against the limit', { timeout: 10000 }, async () => {
  const s = await start();
  try {
    const ws = new WebSocket(s.ws);
    await new Promise((r) => { ws.onopen = r; });
    const code = await new Promise((r) => { ws.onclose = (e) => r(e.code); ws.send(new Uint8Array(300 * 1024)); });
    assert.equal(code, 1009);
    const k = await connect(s, (await session(s, { kind: 'guest' })).value);
    for (let i = 0; i < 30; i++) k.p.sendStateless('not json');
    assert.deepEqual(await k.op({ op: 'add', anchor: BOX, text: 'x', name: 'Kim' }), { rid: 'r1', ok: false, error: 'rate' });
    k.p.destroy();
  } finally { await s.close(); }
});
test("F2: one reader's awareness state reaches no other reader", { timeout: 10000 }, async () => {
  const s = await start();
  try {
    const a = await connect(s, (await session(s, { kind: 'personal', name: 'Anna' })).value);
    const b = await connect(s, (await session(s, { kind: 'personal', name: 'Bo' })).value);
    a.p.setAwarenessField('x', 'y'.repeat(1000));
    await new Promise((r) => setTimeout(r, 300));
    await b.op({ op: 'add', anchor: BOX, text: 'barrier' });
    const foreign = [...b.p.awareness!.getStates().entries()].filter(([id, st]) => id !== b.p.awareness!.clientID && 'x' in st);
    assert.deepEqual(foreign, []);
    a.p.destroy(); b.p.destroy();
  } finally { await s.close(); }
});
test('F3: an op whose storing fails changes nothing, and keeps the hidden text', { timeout: 10000 }, async () => {
  let failNext = false;
  const s = await start(tmp(), { wrap: (c) => ({ ...c, saveState: (n, st, snap) => {
    if (failNext) { failNext = false; throw new Error('disk full'); } c.saveState(n, st, snap); } }) });
  try {
    const boss = await connect(s, (await session(s, { kind: 'personal', name: 'Boss', role: 'admin' })).value);
    const bo = await connect(s, (await session(s, { kind: 'personal', name: 'Bo' })).value);
    const r = await boss.op({ op: 'add', anchor: BOX, text: 'secret' });
    assert.equal((await boss.op({ op: 'hide', thread: r.thread, comment: r.comment })).ok, true);
    failNext = true;
    assert.deepEqual(await boss.op({ op: 'unhide', thread: r.thread, comment: r.comment }), { rid: 'r3', ok: false, error: 'store' });
    assert.equal(s.comments.side.peekHidden(r.comment), 'secret');
    await bo.op({ op: 'add', anchor: { kind: 'page', key: 'page', label: 'P3' }, text: 'barrier' });
    assert.equal('text' in bo.threads()[r.thread].comments[0], false);
    assert.equal((await boss.op({ op: 'unhide', thread: r.thread, comment: r.comment })).ok, true);
    await until(() => bo.threads()[r.thread].comments[0].text === 'secret');
    boss.p.destroy(); bo.p.destroy();
  } finally { await s.close(); }
});
test('F4: a revoked guest stops receiving the page', { timeout: 10000 }, async () => {
  const s = await start(tmp(), { recheckMs: 100 });
  try {
    const g = await session(s, { kind: 'guest' });
    const k = await connect(s, g.value);
    const a = await connect(s, (await session(s, { kind: 'personal', name: 'Anna' })).value);
    s.auth.revoke(g.id);
    await new Promise((r) => setTimeout(r, 400));
    await a.op({ op: 'add', anchor: BOX, text: 'after the revoke' });
    await new Promise((r) => setTimeout(r, 400));
    assert.deepEqual(k.threads(), {});
    k.p.destroy(); a.p.destroy();
  } finally { await s.close(); }
});
test('F6: the same op id twice makes one comment and the same answer', { timeout: 10000 }, async () => {
  const s = await start();
  try {
    const a = await connect(s, (await session(s, { kind: 'personal', name: 'Anna' })).value);
    const r1 = await a.op({ op: 'add', anchor: BOX, text: 'once', opid: 'op-abc' });
    const r2 = await a.op({ op: 'add', anchor: BOX, text: 'once', opid: 'op-abc' });
    assert.equal(r1.ok, true); assert.equal(r2.ok, true);
    assert.equal(r2.comment, r1.comment); assert.equal(r2.thread, r1.thread);
    assert.equal(a.threads()[r1.thread].comments.length, 1);
    const r3 = await a.op({ op: 'add', anchor: BOX, text: 'twice', opid: 'op-def' });
    assert.notEqual(r3.comment, r1.comment);
    a.p.destroy();
  } finally { await s.close(); }
});

// comments updates plan, Task 4: re-anchoring at start
test('main re-anchors from BOOKLIGHT_COMMENTS_ANCHORS before it listens; a bad map stops it', { timeout: 20000 }, async () => {
  const { spawn, spawnSync } = await import('node:child_process');
  const { writeFileSync } = await import('node:fs');
  const Y = await import('yjs');
  const { applyOp, threadsJson } = await import('../src/model.ts');
  const { migrate } = await import('../src/migrate.ts');
  const dir = tmp(), db = join(dir, 'c.db');
  const map = (page: string) => JSON.stringify({ version: 1, pages: { [page]: { 'k-a': { fp: 'a'.repeat(12), lp: 'b'.repeat(12) } } }, moves: [] });
  const store = openCommentsStore(db), doc = new Y.Doc();
  const r = applyOp(doc, { op: 'add', anchor: BOX, text: 'x' }, { id: 'inv-1', name: 'Anna', role: 'member' }, store.side, 'now') as any;
  doc.getMap('threads').get(r.thread).set('anchor', { kind: 'element', key: 'k-a', label: 'A' });
  store.saveState('schemes/old', Y.encodeStateAsUpdate(doc), threadsJson(doc));
  migrate(store, map('schemes/old'), { now: 'then' }); store.close();
  writeFileSync(join(dir, 'map.json'), map('schemes/new'));
  const main = new URL('../src/main.ts', import.meta.url).pathname;
  const env = { ...baseEnv({ BOOKLIGHT_AUTH_DB: join(dir, 'auth.db'), BOOKLIGHT_AUTH_LISTEN: '127.0.0.1:0' }), PATH: process.env.PATH ?? '',
                BOOKLIGHT_COMMENTS_DB: db };
  const bad = spawnSync(process.execPath, [main], { env: { ...env, BOOKLIGHT_COMMENTS_ANCHORS: join(dir, 'nope.json') }, encoding: 'utf8', timeout: 10000 });
  assert.equal(bad.status, 1); assert.match(bad.stderr, /nope\.json/);
  const child = spawn(process.execPath, [main], { env: { ...env, BOOKLIGHT_COMMENTS_ANCHORS: join(dir, 'map.json') } });
  let out = '';
  await new Promise<void>((res) => child.stdout.on('data', (d) => { out += d; if (out.includes('listening')) res(); }));
  assert.match(out, /^booklight-comments: anchors [0-9a-f]{12}: moved 1, orphaned 0, ambiguous 0\n/);
  child.kill('SIGTERM');
  await new Promise((res) => child.on('exit', res));
  const after = openCommentsStore(db);
  const moved = (s: string) => { const d = new Y.Doc(); const st = after.loadState(s); if (st) Y.applyUpdate(d, st); return threadsJson(d); };
  assert.equal(r.thread in moved('schemes/new'), true); assert.equal(r.thread in moved('schemes/old'), false);
  after.close();
});
