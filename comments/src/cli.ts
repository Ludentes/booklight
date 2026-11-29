// booklight-comments: the comments on the server, as one JSON file (comments design, *Export*), and what re-anchoring
// does or did (*When the book changes*).
//   booklight-comments export [--with-hidden]    hidden comments have no text without it, so the file can go into a repository
//   booklight-comments migrate --dry-run <map>   what the next start with this anchor map would move; writes nothing
//   booklight-comments migrations                what the last applied map moved
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { migrate } from './migrate.ts';
import { openCommentsStore } from './store.ts';

const USAGE = 'usage: booklight-comments export [--with-hidden] | migrate --dry-run <map> | migrations';

export function run(argv: string[], env: Record<string, string | undefined>,
                    out: (s: string) => void, err: (s: string) => void): number {
  const [cmd, ...rest] = argv;
  const ok = (cmd === 'export' && rest.every((a) => a === '--with-hidden')) || (cmd === 'migrations' && rest.length === 0) ||
             (cmd === 'migrate' && rest.length === 2 && rest[0] === '--dry-run');
  if (!ok) { err(USAGE); return 2; }
  const path = env.BOOKLIGHT_COMMENTS_DB;
  if (!path) { err('booklight-comments: BOOKLIGHT_COMMENTS_DB is not set'); return 1; }
  let map = '';
  if (cmd === 'migrate')
    try { map = readFileSync(rest[1], 'utf8'); } catch (e) { err(`booklight-comments: ${rest[1]}: ${(e as Error).message}`); return 1; }
  const store = openCommentsStore(path);
  try {
    if (cmd === 'export') out(JSON.stringify(store.exportAll(rest.includes('--with-hidden')), null, 2));
    else if (cmd === 'migrations') out(JSON.stringify(store.lastReport() ?? {}, null, 2));
    else out(JSON.stringify(migrate(store, map, { now: new Date().toISOString(), dryRun: true }).report, null, 2));
    return 0;
  } catch (e) { err(`booklight-comments: ${(e as Error).message}`); return 1; } finally { store.close(); }
}

if (process.argv[1] === fileURLToPath(import.meta.url))
  process.exitCode = run(process.argv.slice(2), process.env, (s) => console.log(s), (s) => console.error(s));
