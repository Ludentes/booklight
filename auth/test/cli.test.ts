import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { baseEnv } from './helpers.ts';

const CLI = fileURLToPath(new URL('../src/cli.ts', import.meta.url));
const run = (env: Record<string, string>, ...args: string[]) =>
  spawnSync(process.execPath, [CLI, ...args], { env: { ...env, PATH: process.env.PATH ?? '' }, encoding: 'utf8' });
const LINK = /^https:\/\/x\.org\/book\/_auth\/redeem\?t=[A-Za-z0-9_-]{43}\n$/;

test('invite prints one redeem link', () => {
  const env = baseEnv();
  const r = run(env, 'invite', '--name', 'Anna');
  assert.equal(r.status, 0, r.stderr); assert.match(r.stdout, LINK);
  const g = run(env, 'invite', '--guest');
  assert.equal(g.status, 0, g.stderr); assert.match(g.stdout, LINK);
});
test('list shows roles; revoke reports unknown ids', () => {
  const env = baseEnv();
  assert.equal(run(env, 'invite', '--name', 'A', '--role', 'admin').status, 0);
  const l = run(env, 'list');
  assert.equal(l.status, 0); assert.match(l.stdout, /admin/); assert.match(l.stdout, /\bA\b/);
  assert.equal(run(env, 'revoke', '1').status, 0);
  assert.match(run(env, 'list').stdout, /revoked/);
  assert.equal(run(env, 'revoke', '9').status, 1);
});
test('no command prints usage and exits 2', () => {
  const r = run(baseEnv());
  assert.equal(r.status, 2); assert.match(r.stderr, /usage/i);
});
test('a bad role exits 2', () => {
  assert.equal(run(baseEnv(), 'invite', '--name', 'A', '--role', 'boss').status, 2);
});
