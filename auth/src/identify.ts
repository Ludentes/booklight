// A request's cookie header → who is reading (auth design, *Identity and roles*). This is the seam a single sign-on
// adapter would replace; the endpoints and a comment service only see an Identity.
import type { Config } from './config.ts';
import { sessionCookies, verify } from './session.ts';
import type { Role, Store } from './store.ts';

export type Identity = { id: string; name: string; role: Role };

export function identify(cookieHeader: string | undefined, store: Store, config: Config, now: number): Identity | null {
  for (const value of sessionCookies(cookieHeader)) {
    const s = verify(value, config.secret, now);
    if (!s) continue;
    if (s.inv === 0) {
      if (config.mode === 'open' && s.gid) return { id: `guest-${s.gid}`, name: 'guest', role: 'guest' };
      continue;
    }
    const inv = store.get(s.inv);
    if (!inv || inv.revoked_at) continue;
    if (inv.kind === 'guest') {
      if (s.gid) return { id: `guest-${s.gid}`, name: 'guest', role: 'guest' };
      continue;
    }
    return { id: `inv-${inv.id}`, name: inv.name!, role: inv.role };
  }
  return null;
}
