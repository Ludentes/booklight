// The comments server (comments design, *The service*): one Hocuspocus server, one port, for the auth endpoints, the
// comments client bundle and the page documents. Every connection is read-only; a reader changes a document only by
// sending an op, which is checked against their identity, applied here, stored, and only then acknowledged.
import { createHash } from 'node:crypto';
import type { IncomingMessage, ServerResponse } from 'node:http';
import { Server } from '@hocuspocus/server';
import * as Y from 'yjs';
import type { Config } from '../../auth/src/config.ts';
import { identify, type Identity } from '../../auth/src/identify.ts';
import { authHandler } from '../../auth/src/server.ts';
import { COOKIE } from '../../auth/src/session.ts';
import type { Store } from '../../auth/src/store.ts';
import { applyOp, parseOp, threadsJson, type Actor } from './model.ts';
import type { CommentsStore } from './store.ts';

export const DOC_NAME = /^[a-z0-9][a-z0-9/_-]{0,199}$/;
const RATE = 30, WINDOW_MS = 60_000;
const MAX_FRAME = 256 * 1024;   // readers send ops and sync handshakes only; the document itself flows to them

type Ctx = { who: Actor; cookie: string };

export function createCommentsServer(config: Config, auth: Store, comments: CommentsStore,
                                     opts: { clientJs?: string; now?: () => number; recheckMs?: number } = {}): Server {
  const now = opts.now ?? (() => Math.floor(Date.now() / 1000));
  const handleAuth = authHandler(config, auth, { comments: true, now });
  const wsPath = `${config.base}_comments`;
  const clientPath = `${wsPath}/client.js`;
  const etag = opts.clientJs === undefined ? '' : `"${createHash('sha256').update(opts.clientJs).digest('hex').slice(0, 16)}"`;
  const hits = new Map<string, number[]>();
  const limited = (id: string) => {
    const t = Date.now();
    const recent = (hits.get(id) ?? []).filter((x) => t - x < WINDOW_MS);
    if (recent.length >= RATE) { hits.set(id, recent); return true; }
    recent.push(t); hits.set(id, recent);
    if (hits.size > 10_000) for (const [k, v] of hits) if (v.every((x) => t - x >= WINDOW_MS)) hits.delete(k);
    return false;
  };
  // The cookie a browser sent, plus the provider's token read as a session value (Node clients, tests): the first
  // that verifies wins, as in identify.
  const who = (cookie: string): Actor | null => {
    const id: Identity | null = identify(cookie, auth, config, now());
    return id ? { id: id.id, name: id.name, role: id.role as Actor['role'] } : null;
  };
  const store = (name: string, doc: Y.Doc) => comments.saveState(name, Y.encodeStateAsUpdate(doc), threadsJson(doc));
  let recheck: ReturnType<typeof setInterval> | undefined;
  let server: Server;
  // Readers whose invite was revoked (or whose session expired) are dropped, not only refused their next op.
  const dropRevoked = () => server.hocuspocus.documents.forEach((d) => d.getConnections().forEach((c) => {
    if (!who((c.context as Ctx).cookie)) c.close({ code: 4401, reason: 'no-session' });
  }));

  server = new Server({
    name: 'booklight-comments', address: config.host, port: config.port, quiet: true, stopOnSignals: false,
    websocketOptions: { maxPayload: MAX_FRAME },
    async onListen() { recheck = setInterval(dropRevoked, opts.recheckMs ?? 60_000); },
    async onDestroy() { clearInterval(recheck); },
    // presence is not a feature: a reader's awareness state is dropped before it is applied or sent on
    async beforeHandleAwareness({ states, removedClients }: { states: Map<number, unknown>; removedClients: Set<number> }) {
      states.clear(); removedClients.clear();
    },
    async onRequest({ request, response }: { request: IncomingMessage; response: ServerResponse }) {
      if (handleAuth(request, response)) throw null;
      const path = new URL(request.url ?? '/', 'http://local').pathname;
      if (path === clientPath && opts.clientJs !== undefined) {
        const head = { 'Cache-Control': 'no-cache', ETag: etag };
        if (request.headers['if-none-match'] === etag) response.writeHead(304, head).end();
        else response.writeHead(200, { ...head, 'Content-Type': 'text/javascript; charset=utf-8' }).end(opts.clientJs);
      } else response.writeHead(404, { 'Cache-Control': 'no-store' }).end();
      throw null;   // answered: Hocuspocus's own reply is skipped
    },
    async onUpgrade({ request, socket }: { request: IncomingMessage; socket: any }) {
      const path = new URL(request.url ?? '/', 'http://local').pathname;
      const origin = request.headers.origin;
      if (path === wsPath && (origin === undefined || origin === config.origin)) return;
      socket.end(`HTTP/1.1 ${path === wsPath ? 403 : 404} Refused\r\nConnection: close\r\nContent-Length: 0\r\n\r\n`);
      throw null;   // a falsy throw: refused without an error (a truthy one would be an unhandled rejection)
    },
    async onAuthenticate({ documentName, requestHeaders, token, connectionConfig }) {
      if (!DOC_NAME.test(documentName)) throw new Error('bad-document');
      const cookie = `${requestHeaders.get('cookie') ?? ''}; ${COOKIE}=${token ?? ''}`;
      const actor = who(cookie);
      if (!actor) throw new Error('no-session');
      connectionConfig.readOnly = true;
      return { who: actor, cookie } satisfies Ctx;
    },
    async onLoadDocument({ document, documentName }) {
      const state = comments.loadState(documentName);
      if (state) Y.applyUpdate(document, state);
    },
    async onStoreDocument({ document, documentName }) { store(documentName, document); },
    async onStateless({ connection, document, documentName, payload }) {
      const ctx = connection.context as Ctx;
      const reply = (m: object) => connection.sendStateless(JSON.stringify(m));
      const limitedNow = limited(ctx.who.id);   // every message counts, malformed ones too, before any parsing
      const parsed = parseOp(payload);
      if ('error' in parsed) return reply({ rid: parsed.rid, ok: false, error: limitedNow ? 'rate' : parsed.error });
      const { rid, op, opid } = parsed;
      if (limitedNow) return reply({ rid, ok: false, error: 'rate' });
      const actor = who(ctx.cookie);   // again: a revoked invite stops here, mid-connection
      if (!actor) return reply({ rid, ok: false, error: 'no-session' });
      const at = new Date(now() * 1000).toISOString();
      if (op.op === 'show-hidden') return reply({ rid, ...applyOp(document, op, actor, comments.side, at) });
      const done = opid ? comments.findOp(actor.id, opid) : null;
      if (done) return reply({ rid, ...done });   // a retry of an applied op: the same answer, nothing applied again
      // The op runs on a copy; the copy, the side tables and the log commit together, and only then does the live
      // document (and every reader) get the change. A failed commit leaves all of them as they were.
      const scratch = new Y.Doc();
      Y.applyUpdate(scratch, Y.encodeStateAsUpdate(document));
      let result;
      try {
        result = comments.transaction(() => {
          const r = applyOp(scratch, op, actor, comments.side, at);
          if (r.ok) {
            store(documentName, scratch);
            const guestName = actor.role === 'guest' && 'name' in op ? op.name?.trim() : undefined;
            comments.logOp(documentName, { ...actor, guestName }, op, r, opid);
          }
          return r;
        });
      } catch {
        scratch.destroy();
        return reply({ rid, ok: false, error: 'store' });
      }
      if (result.ok) Y.applyUpdate(document, Y.encodeStateAsUpdate(scratch, Y.encodeStateVector(document)));
      scratch.destroy();
      reply({ rid, ...result });
    },
  });
  return server;
}
