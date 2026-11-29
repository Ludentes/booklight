import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { openStore } from '../src/store.ts';
import { tmpDb } from './helpers.ts';

test('a personal invite stores only the token hash', () => {
  const path = tmpDb(); const s = openStore(path);
  const { invite, token } = s.createInvite({ kind: 'personal', name: 'Anna' });
  assert.match(token, /^[A-Za-z0-9_-]{43}$/);
  s.close();
  const raw = readFileSync(path).toString('latin1');
  assert.ok(!raw.includes(token));
  assert.ok(raw.includes(createHash('sha256').update(token).digest('hex')));
  const again = openStore(path);
  const found = again.findByToken(token)!;
  assert.equal(found.id, invite.id); assert.equal(found.name, 'Anna'); assert.equal(found.role, 'member');
  assert.equal(found.kind, 'personal');
});
test('a guest invite has role guest and no name', () => {
  const s = openStore(tmpDb());
  const { invite } = s.createInvite({ kind: 'guest' });
  assert.equal(invite.role, 'guest'); assert.equal(invite.name, null);
});
test('a guest invite cannot carry a role, a personal one needs a name', () => {
  const s = openStore(tmpDb());
  assert.throws(() => s.createInvite({ kind: 'guest', role: 'admin' }));
  assert.throws(() => s.createInvite({ kind: 'personal' }));
});
test('revoke', () => {
  const s = openStore(tmpDb());
  const { invite, token } = s.createInvite({ kind: 'personal', name: 'B', role: 'admin' });
  assert.equal(s.revoke(invite.id), true);
  assert.equal(s.findByToken(token), null);
  assert.ok(s.get(invite.id)!.revoked_at);
  assert.equal(s.revoke(999), false);
  assert.equal(s.findByToken('nope'), null);
});
test('list is in id order', () => {
  const s = openStore(tmpDb());
  s.createInvite({ kind: 'personal', name: 'A' }); s.createInvite({ kind: 'guest' });
  assert.deepEqual(s.list().map((i) => i.id), [1, 2]);
});
