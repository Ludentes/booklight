import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadConfig } from '../src/config.ts';
import { identify } from '../src/identify.ts';
import { sign } from '../src/session.ts';
import { openStore } from '../src/store.ts';
import { baseEnv } from './helpers.ts';

const NOW = 2_000_000_000;
const setup = (mode = 'closed') => {
  const config = loadConfig(baseEnv({ BOOKLIGHT_AUTH_MODE: mode }));
  return { config, store: openStore(config.db) };
};
const cookie = (...values: string[]) => values.map((v) => `booklight_session=${v}`).join('; ');

test('member, admin and guest identities', () => {
  const { config, store } = setup();
  const anna = store.createInvite({ kind: 'personal', name: 'Anna' }).invite;
  const boss = store.createInvite({ kind: 'personal', name: 'Boss', role: 'admin' }).invite;
  const guest = store.createInvite({ kind: 'guest' }).invite;
  const id = (s: object) => identify(cookie(sign({ iat: NOW, ...s } as never, config.secret)), store, config, NOW);
  assert.deepEqual(id({ inv: anna.id }), { id: `inv-${anna.id}`, name: 'Anna', role: 'member' });
  assert.deepEqual(id({ inv: boss.id }), { id: `inv-${boss.id}`, name: 'Boss', role: 'admin' });
  assert.deepEqual(id({ inv: guest.id, gid: 'abc' }), { id: 'guest-abc', name: 'guest', role: 'guest' });
  assert.equal(id({ inv: guest.id }), null);   // a guest session without a browser id is not a session
  assert.equal(id({ inv: 99 }), null);
});
test('no cookie is no identity', () => {
  const { config, store } = setup();
  assert.equal(identify(undefined, store, config, NOW), null);
});
test('a revoked personal invite ends its sessions', () => {
  const { config, store } = setup();
  const anna = store.createInvite({ kind: 'personal', name: 'Anna' }).invite;
  const c = cookie(sign({ inv: anna.id, iat: NOW }, config.secret));
  assert.ok(identify(c, store, config, NOW));
  store.revoke(anna.id);
  assert.equal(identify(c, store, config, NOW), null);
});
test('test_revoked_guest_invite_ends_guest_sessions', () => {
  const { config, store } = setup('open');
  const g = store.createInvite({ kind: 'guest' }).invite;
  const a = cookie(sign({ inv: g.id, gid: 'a', iat: NOW }, config.secret));
  const b = cookie(sign({ inv: g.id, gid: 'b', iat: NOW }, config.secret));
  const open = cookie(sign({ inv: 0, gid: 'o', iat: NOW }, config.secret));
  store.revoke(g.id);
  assert.equal(identify(a, store, config, NOW), null);
  assert.equal(identify(b, store, config, NOW), null);
  assert.deepEqual(identify(open, store, config, NOW), { id: 'guest-o', name: 'guest', role: 'guest' });
});
test('an open-mode guest session is nothing in closed mode', () => {
  const { config, store } = setup('closed');
  assert.equal(identify(cookie(sign({ inv: 0, gid: 'o', iat: NOW }, config.secret)), store, config, NOW), null);
});
test('test_identify_picks_the_cookie_that_verifies', () => {
  const { config, store } = setup();
  const anna = store.createInvite({ kind: 'personal', name: 'Anna' }).invite;
  const foreign = sign({ inv: anna.id, iat: NOW }, Buffer.from('f'.repeat(40)));
  const good = sign({ inv: anna.id, iat: NOW }, config.secret);
  assert.equal(identify(cookie(foreign, good), store, config, NOW)?.name, 'Anna');
  assert.equal(identify(cookie(foreign, 'junk'), store, config, NOW), null);
});
