// booklight-auth: issue, list and revoke invites on the server (auth design, *Invites*).
//   booklight-auth invite --name <name> [--role member|admin]
//   booklight-auth invite --guest
//   booklight-auth list
//   booklight-auth revoke <id>
import { fileURLToPath } from 'node:url';
import { loadConfig, type Config } from './config.ts';
import { openStore } from './store.ts';

export const redeemLink = (config: Config, token: string): string => `${config.origin}${config.base}_auth/redeem?t=${token}`;

const USAGE = 'usage: booklight-auth invite --name <name> [--role member|admin] | invite --guest | list | revoke <id>';

export function run(argv: string[], env: Record<string, string | undefined>,
                    out: (s: string) => void, err: (s: string) => void): number {
  const [cmd, ...rest] = argv;
  if (!cmd || !['invite', 'list', 'revoke'].includes(cmd)) { err(USAGE); return 2; }
  let config: Config;
  try { config = loadConfig(env); } catch (e) { err((e as Error).message); return 1; }
  const store = openStore(config.db);
  try {
    if (cmd === 'invite') {
      const opt = (name: string) => { const i = rest.indexOf(name); return i >= 0 ? rest[i + 1] : undefined; };
      if (rest.includes('--guest')) {
        out(redeemLink(config, store.createInvite({ kind: 'guest' }).token)); return 0;
      }
      const name = opt('--name'); const role = opt('--role') ?? 'member';
      if (!name || (role !== 'member' && role !== 'admin')) { err(USAGE); return 2; }
      out(redeemLink(config, store.createInvite({ kind: 'personal', name, role }).token)); return 0;
    }
    if (cmd === 'list') {
      for (const i of store.list()) {
        out([i.id, i.kind, i.role, i.name ?? '-', i.created, i.revoked_at ? `revoked ${i.revoked_at}` : 'active'].join('\t'));
      }
      return 0;
    }
    const id = Number(rest[0]);
    if (!Number.isInteger(id)) { err(USAGE); return 2; }
    if (!store.revoke(id)) { err(`booklight-auth: no active invite ${rest[0]}`); return 1; }
    return 0;
  } finally { store.close(); }
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  process.exitCode = run(process.argv.slice(2), process.env, (s) => console.log(s), (s) => console.error(s));
}
