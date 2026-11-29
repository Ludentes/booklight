import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadConfig } from '../src/config.ts';
import { baseEnv } from './helpers.ts';

test('missing secret is refused', () => {
  const env = baseEnv(); delete env.BOOKLIGHT_AUTH_SECRET;
  assert.throws(() => loadConfig(env), /BOOKLIGHT_AUTH_SECRET/);
});
test('a short secret is refused', () => {
  assert.throws(() => loadConfig(baseEnv({ BOOKLIGHT_AUTH_SECRET: 'y'.repeat(31) })), /at least 32/);
});
test('missing db or origin is refused by name', () => {
  for (const name of ['BOOKLIGHT_AUTH_DB', 'BOOKLIGHT_AUTH_ORIGIN']) {
    const env = baseEnv(); delete env[name];
    assert.throws(() => loadConfig(env), new RegExp(name));
  }
});
test('defaults', () => {
  const c = loadConfig(baseEnv());
  assert.equal(c.host, '127.0.0.1'); assert.equal(c.port, 4390); assert.equal(c.base, '/book/');
  assert.equal(c.mode, 'closed'); assert.equal(c.insecure, false); assert.equal(c.origin, 'https://x.org');
  assert.equal(c.secret.length, 40);
});
test('base and origin are normalised', () => {
  const c = loadConfig(baseEnv({ BOOKLIGHT_AUTH_BASE: '/docs', BOOKLIGHT_AUTH_ORIGIN: 'https://x.org/' }));
  assert.equal(c.base, '/docs/'); assert.equal(c.origin, 'https://x.org');
});
test('listen, insecure and open mode are read', () => {
  const c = loadConfig(baseEnv({ BOOKLIGHT_AUTH_LISTEN: '0.0.0.0:5000', BOOKLIGHT_AUTH_INSECURE: '1',
                                 BOOKLIGHT_AUTH_MODE: 'open' }));
  assert.equal(c.host, '0.0.0.0'); assert.equal(c.port, 5000); assert.equal(c.insecure, true); assert.equal(c.mode, 'open');
});
test('an unknown mode is refused', () => {
  assert.throws(() => loadConfig(baseEnv({ BOOKLIGHT_AUTH_MODE: 'wide' })), /BOOKLIGHT_AUTH_MODE/);
});
test('test_origin_is_canonical_web_origin', () => {
  assert.equal(loadConfig(baseEnv({ BOOKLIGHT_AUTH_ORIGIN: 'https://Book.Example.org:443/' })).origin, 'https://book.example.org');
  assert.equal(loadConfig(baseEnv({ BOOKLIGHT_AUTH_ORIGIN: 'http://x.org:80' })).origin, 'http://x.org');
  assert.equal(loadConfig(baseEnv({ BOOKLIGHT_AUTH_ORIGIN: 'http://x.org:8080' })).origin, 'http://x.org:8080');
  for (const bad of ['https://x.org/a', 'https://x.org?q', 'ftp://x.org', 'x.org'])
    assert.throws(() => loadConfig(baseEnv({ BOOKLIGHT_AUTH_ORIGIN: bad })), /BOOKLIGHT_AUTH_ORIGIN/, bad);
});
