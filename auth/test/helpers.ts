import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export const SECRET = 'x'.repeat(40);
export const tmpDb = (): string => join(mkdtempSync(join(tmpdir(), 'booklight-auth-')), 'auth.db');
export const baseEnv = (over: Record<string, string> = {}): Record<string, string> => ({
  BOOKLIGHT_AUTH_SECRET: SECRET, BOOKLIGHT_AUTH_DB: tmpDb(), BOOKLIGHT_AUTH_ORIGIN: 'https://x.org', ...over,
});
