// The service's settings, all from the environment (auth design, *The service*). A wrong or missing one is an error
// at start, never a default that quietly opens the book.
export type Config = {
  secret: Buffer; db: string; host: string; port: number;
  base: string;      // the book's base path, starting and ending with /
  insecure: boolean; // no Secure on the cookie (a plain-HTTP deployment)
  mode: 'closed' | 'open';
  origin: string;    // scheme://host[:port], no trailing slash
};

const fail = (msg: string): never => { throw new Error(`booklight-auth: ${msg}`); };

// The origin as a browser serializes it (lower-case host, no default port), so logout's Origin check compares like
// with like. Anything beyond scheme://host[:port] is refused.
function webOrigin(raw: string): string {
  let u: URL;
  try { u = new URL(raw); } catch { return fail(`BOOKLIGHT_AUTH_ORIGIN is not scheme://host: ${raw}`); }
  const extra = u.pathname.replace(/\/+$/, '') !== '' || u.search !== '' || u.hash !== '' || u.username !== '' || u.password !== '';
  if (!/^https?:$/.test(u.protocol) || extra || raw.includes('?') || raw.includes('#'))
    fail(`BOOKLIGHT_AUTH_ORIGIN is not scheme://host: ${raw}`);
  return u.origin;
}

export function loadConfig(env: Record<string, string | undefined>): Config {
  const secret = env.BOOKLIGHT_AUTH_SECRET ?? fail('BOOKLIGHT_AUTH_SECRET is not set');
  if (Buffer.byteLength(secret) < 32) fail('BOOKLIGHT_AUTH_SECRET must be at least 32 bytes');
  const db = env.BOOKLIGHT_AUTH_DB || fail('BOOKLIGHT_AUTH_DB is not set');
  const origin = webOrigin(env.BOOKLIGHT_AUTH_ORIGIN || fail('BOOKLIGHT_AUTH_ORIGIN is not set'));
  const listen = env.BOOKLIGHT_AUTH_LISTEN || '127.0.0.1:4390';
  const m = /^(.+):(\d+)$/.exec(listen) ?? fail(`BOOKLIGHT_AUTH_LISTEN is not host:port: ${listen}`);
  let base = env.BOOKLIGHT_AUTH_BASE || '/book/';
  if (!base.startsWith('/')) base = '/' + base;
  if (!base.endsWith('/')) base += '/';
  const mode = env.BOOKLIGHT_AUTH_MODE || 'closed';
  if (mode !== 'closed' && mode !== 'open') fail(`BOOKLIGHT_AUTH_MODE is closed or open, not ${mode}`);
  return { secret: Buffer.from(secret), db, host: m[1], port: Number(m[2]), base,
           insecure: env.BOOKLIGHT_AUTH_INSECURE === '1', mode: mode as Config['mode'], origin };
}
