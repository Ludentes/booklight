// The session cookie (auth design, *Sessions*): base64url(JSON) "." base64url(HMAC-SHA256), checked in constant time.
import { createHmac, timingSafeEqual } from 'node:crypto';

export type Session = { inv: number; gid?: string; iat: number };   // inv 0 = an open-mode guest
export const MAX_AGE = 180 * 86400;
export const COOKIE = 'booklight_session';

const mac = (body: string, secret: Buffer) => createHmac('sha256', secret).update(body).digest();

export function sign(s: Session, secret: Buffer): string {
  const body = Buffer.from(JSON.stringify(s)).toString('base64url');
  return `${body}.${mac(body, secret).toString('base64url')}`;
}

export function verify(value: string, secret: Buffer, now: number): Session | null {
  const parts = value.split('.');
  if (parts.length !== 2 || !parts[0] || !parts[1]) return null;
  const given = Buffer.from(parts[1], 'base64url');
  const want = mac(parts[0], secret);
  if (given.length !== want.length || !timingSafeEqual(given, want)) return null;
  let s: unknown;
  try { s = JSON.parse(Buffer.from(parts[0], 'base64url').toString('utf8')); } catch { return null; }
  const o = s as Session;
  if (!o || typeof o !== 'object' || !Number.isInteger(o.inv) || o.inv < 0 || !Number.isInteger(o.iat)) return null;
  if (o.gid !== undefined && (typeof o.gid !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(o.gid))) return null;
  if (o.iat > now + 60 || now - o.iat > MAX_AGE) return null;
  return o.gid === undefined ? { inv: o.inv, iat: o.iat } : { inv: o.inv, gid: o.gid, iat: o.iat };
}

export function sessionCookies(header: string | undefined): string[] {
  if (!header) return [];
  return header.split(';').map((p) => p.trim()).filter((p) => p.startsWith(`${COOKIE}=`)).map((p) => p.slice(COOKIE.length + 1));
}
