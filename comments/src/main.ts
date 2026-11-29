// Start the comments service from the environment (comments design, *The service*): the auth endpoints, the client
// bundle and the websocket on one port. The auth settings are auth's own; BOOKLIGHT_COMMENTS_DB is added. A bad
// setting exits 1 with its message; SIGTERM stores every open document, then exits 0. With BOOKLIGHT_COMMENTS_ANCHORS,
// threads are re-anchored to that build's anchor map first (comments design, *When the book changes*).
import { existsSync, readFileSync } from 'node:fs';
import { loadConfig } from '../../auth/src/config.ts';
import { openStore } from '../../auth/src/store.ts';
import { migrate } from './migrate.ts';
import { createCommentsServer } from './server.ts';
import { openCommentsStore } from './store.ts';

try {
  const config = loadConfig(process.env);
  const db = process.env.BOOKLIGHT_COMMENTS_DB || (() => { throw new Error('booklight-comments: BOOKLIGHT_COMMENTS_DB is not set'); })();
  const bundle = new URL('../dist/client.js', import.meta.url);
  const clientJs = existsSync(bundle) ? readFileSync(bundle, 'utf8') : undefined;
  const comments = openCommentsStore(db);
  const anchors = process.env.BOOKLIGHT_COMMENTS_ANCHORS;
  if (anchors) {
    let text: string, r;
    try { text = readFileSync(anchors, 'utf8'); r = migrate(comments, text, { now: new Date().toISOString() }); }
    catch (e) { throw new Error(`booklight-comments: BOOKLIGHT_COMMENTS_ANCHORS ${anchors}: ${(e as Error).message}`); }
    console.log(r.changed
      ? `booklight-comments: anchors ${r.sha}: moved ${r.report.moved.length}, orphaned ${r.report.orphaned.length}, ambiguous ${r.report.ambiguous.length}`
      : `booklight-comments: anchors ${r.sha}: as last applied`);
  }
  const server = createCommentsServer(config, openStore(config.db), comments, { clientJs });
  for (const sig of ['SIGTERM', 'SIGINT'] as const)   // before the listening line: a stop right after start still stores
    process.once(sig, () => { server.destroy().then(() => process.exit(0), () => process.exit(1)); });
  await server.listen();
  console.log(`booklight-comments: listening on ${config.host}:${server.address.port} base ${config.base} mode ${config.mode}` +
              (clientJs === undefined ? ' (no client bundle: run build:client)' : ''));
} catch (e) {
  console.error((e as Error).message);
  process.exit(1);
}
