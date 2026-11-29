// The HTTP endpoints (auth design, *The service*): check (for nginx auth_request), redeem, me, logout. Paths are
// relative to the book's base; anything else is 404.
import { randomBytes } from 'node:crypto';
import http from 'node:http';
import type { Config } from './config.ts';
import { identify, type Identity } from './identify.ts';
import { COOKIE, MAX_AGE, sign, type Session } from './session.ts';
import type { Store } from './store.ts';

const LIMIT = 10, WINDOW_MS = 60_000;

export type AuthOptions = { comments?: boolean; now?: () => number };

// The endpoints as a request handler, for this service's own server and for the comments service's (one port, one
// process). Answers and returns true for any path under <base>_auth/; returns false, untouched, for anything else.
export function authHandler(config: Config, store: Store, opts: AuthOptions = {}):
    (req: http.IncomingMessage, res: http.ServerResponse) => boolean {
  const now = opts.now ?? (() => Math.floor(Date.now() / 1000));
  const hits = new Map<string, number[]>();
  const limited = (ip: string) => {
    const t = Date.now();
    const recent = (hits.get(ip) ?? []).filter((x) => t - x < WINDOW_MS);
    recent.push(t); hits.set(ip, recent);
    if (hits.size > 10_000) for (const [k, v] of hits) if (v.every((x) => t - x >= WINDOW_MS)) hits.delete(k);
    return recent.length > LIMIT;
  };
  const cookie = (s: Session) =>
    `${COOKIE}=${sign(s, config.secret)}; Path=${config.base}; Max-Age=${MAX_AGE}; HttpOnly; SameSite=Lax` +
    (config.insecure ? '' : '; Secure');
  const cleared = `${COOKIE}=; Path=${config.base}; Max-Age=0; HttpOnly; SameSite=Lax` + (config.insecure ? '' : '; Secure');
  const invitePage = `${config.base}invite-needed/`;
  const gid = () => randomBytes(16).toString('base64url');
  // Where redeem sends the reader: a path in this book, canonicalised (dot segments resolved, non-ASCII escaped) so
  // what the browser follows is what was checked; anything else, or anything with a control character, is the base.
  const safeNext = (next: string | null) => {
    if (!next || !next.startsWith(config.base) || next.includes('//') || next.includes('\\') || /[\u0000-\u001f\u007f]/.test(next))
      return config.base;
    const u = new URL(next, 'http://local');
    if (u.origin !== 'http://local' || !u.pathname.startsWith(config.base)) return config.base;
    return u.pathname + u.search + u.hash;
  };
  const identityHeaders = (who: Identity) => ({
    'X-Booklight-User': encodeURIComponent(who.name), 'X-Booklight-Role': who.role, 'X-Booklight-Id': who.id,
  });

  return (req, res) => {
    const url = new URL(req.url ?? '/', 'http://local');
    const send = (status: number, headers: Record<string, string> = {}, body = ''): true => {
      res.writeHead(status, { 'Cache-Control': 'no-store', ...headers }); res.end(body); return true;
    };
    const json = (status: number, data: object) => send(status, { 'Content-Type': 'application/json' }, JSON.stringify(data));
    if (!url.pathname.startsWith(`${config.base}_auth/`)) return false;
    const route = url.pathname.slice(config.base.length + '_auth/'.length);
    const who = identify(req.headers.cookie, store, config, now());

    if (route === 'check' && req.method === 'GET') {
      if (who) return send(204, identityHeaders(who));
      if (config.mode !== 'open') return send(401);
      const s = { inv: 0, gid: gid(), iat: now() };
      return send(204, { ...identityHeaders({ id: `guest-${s.gid}`, name: 'guest', role: 'guest' }),
                         'X-Booklight-Set-Cookie': cookie(s) });
    }
    if (route === 'redeem' && req.method === 'GET') {
      const ip = String(req.headers['x-real-ip'] ?? req.socket.remoteAddress ?? '');
      const nr = { 'Referrer-Policy': 'no-referrer' };
      if (limited(ip)) return send(429, nr);
      const inv = store.findByToken(url.searchParams.get('t') ?? '');
      if (!inv) return send(303, { ...nr, Location: invitePage });
      const s: Session = inv.kind === 'guest' ? { inv: inv.id, gid: gid(), iat: now() } : { inv: inv.id, iat: now() };
      return send(303, { ...nr, 'Set-Cookie': cookie(s), Location: safeNext(url.searchParams.get('next')) });
    }
    if (route === 'me' && req.method === 'GET')
      return who ? json(200, { name: who.name, role: who.role, id: who.id, ...(opts.comments ? { comments: true } : {}) }) : json(401, {});
    if (route === 'logout') {
      if (req.method !== 'POST') return send(405, { Allow: 'POST' });
      if (req.headers.origin !== config.origin) return send(403);
      return send(303, { 'Set-Cookie': cleared, Location: invitePage });
    }
    return send(404);
  };
}

export function createAuthServer(config: Config, store: Store, now?: () => number) {
  const handle = authHandler(config, store, { now });
  return http.createServer((req, res) => {
    if (!handle(req, res)) { res.writeHead(404, { 'Cache-Control': 'no-store' }); res.end(); }
  });
}
