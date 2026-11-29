// Invites in one SQLite file (auth design, *Invites*). Only a token's SHA-256 is stored; the token itself exists only
// in the link the CLI prints.
import { createHash, randomBytes } from 'node:crypto';
import { DatabaseSync } from 'node:sqlite';

export type Role = 'member' | 'admin' | 'guest';
export type Invite = {
  id: number; kind: 'personal' | 'guest'; name: string | null; role: Role; created: string; revoked_at: string | null;
};
export type Store = {
  createInvite(o: { kind: 'personal' | 'guest'; name?: string; role?: 'member' | 'admin' }): { invite: Invite; token: string };
  findByToken(token: string): Invite | null;   // not revoked
  get(id: number): Invite | null;              // revoked included
  list(): Invite[];
  revoke(id: number): boolean;
  close(): void;
};

const hash = (token: string) => createHash('sha256').update(token).digest('hex');
const COLS = 'id, kind, name, role, created, revoked_at';

export function openStore(path: string): Store {
  const db = new DatabaseSync(path);
  db.exec(`CREATE TABLE IF NOT EXISTS invites (
    id INTEGER PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('personal', 'guest')), name TEXT,
    role TEXT NOT NULL CHECK (role IN ('member', 'admin', 'guest')), token_sha256 TEXT NOT NULL UNIQUE,
    created TEXT NOT NULL, revoked_at TEXT)`);
  const row = (r: unknown) => (r ? { ...(r as Invite) } : null);
  return {
    createInvite({ kind, name, role }) {
      if (kind === 'guest' && role) throw new Error('booklight-auth: a guest invite has no role');
      if (kind === 'personal' && !name) throw new Error('booklight-auth: a personal invite needs a name');
      const token = randomBytes(32).toString('base64url');
      const r = db.prepare(`INSERT INTO invites (kind, name, role, token_sha256, created) VALUES (?, ?, ?, ?, ?)`)
        .run(kind, kind === 'guest' ? null : name!, kind === 'guest' ? 'guest' : (role ?? 'member'), hash(token),
             new Date().toISOString());
      return { invite: this.get(Number(r.lastInsertRowid))!, token };
    },
    findByToken: (token) => row(db.prepare(`SELECT ${COLS} FROM invites WHERE token_sha256 = ? AND revoked_at IS NULL`)
      .get(hash(token))),
    get: (id) => row(db.prepare(`SELECT ${COLS} FROM invites WHERE id = ?`).get(id)),
    list: () => db.prepare(`SELECT ${COLS} FROM invites ORDER BY id`).all().map((r) => row(r)!),
    revoke: (id) => Number(db.prepare(`UPDATE invites SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL`)
      .run(new Date().toISOString(), id).changes) === 1,
    close: () => db.close(),
  };
}
