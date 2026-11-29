import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MAX_AGE, sessionCookies, sign, verify } from '../src/session.ts';

const K = Buffer.from('k'.repeat(40));
const NOW = 2_000_000_000;

test('sign and verify round trip', () => {
  assert.deepEqual(verify(sign({ inv: 3, iat: NOW }, K), K, NOW), { inv: 3, iat: NOW });
  assert.deepEqual(verify(sign({ inv: 2, gid: 'g1', iat: NOW }, K), K, NOW), { inv: 2, gid: 'g1', iat: NOW });
});
test('a changed character in either half is refused', () => {
  const v = sign({ inv: 3, iat: NOW }, K);
  const dot = v.indexOf('.');
  for (const i of [0, dot - 1, dot + 1, v.length - 1]) {
    const c = v[i] === 'A' ? 'B' : 'A';
    assert.equal(verify(v.slice(0, i) + c + v.slice(i + 1), K, NOW), null, `position ${i}`);
  }
});
test('malformed values are no session', () => {
  for (const v of ['x', '', 'a.b.c', '.', 'e30.']) assert.equal(verify(v, K, NOW), null, v);
});
test('age limit and future dates', () => {
  assert.equal(verify(sign({ inv: 1, iat: NOW - 181 * 86400 }, K), K, NOW), null);
  assert.ok(verify(sign({ inv: 1, iat: NOW - 179 * 86400 }, K), K, NOW));
  assert.equal(verify(sign({ inv: 1, iat: NOW + 3600 }, K), K, NOW), null);
  assert.equal(MAX_AGE, 15552000);
});
test('another secret is refused', () => {
  assert.equal(verify(sign({ inv: 1, iat: NOW }, Buffer.from('z'.repeat(40))), K, NOW), null);
});
test('a payload of the wrong shape is refused even when signed', () => {
  // signed by us but not a session: never trust it
  assert.equal(verify(sign({ inv: 'x', iat: NOW } as never, K), K, NOW), null);
});
test('every booklight_session cookie is read', () => {
  assert.deepEqual(sessionCookies('a=1; booklight_session=X; booklight_session=Y'), ['X', 'Y']);
  assert.deepEqual(sessionCookies(undefined), []);
  assert.deepEqual(sessionCookies('other=1'), []);
});
