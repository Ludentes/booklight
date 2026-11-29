// The comments client (comments design, *In the book's pages*), served by the comments service at
// <base>_comments/client.js and loaded by AuthStatus only when _auth/me says comments are on. It reads the page's
// document live and writes only by sending ops, which the server checks and applies.
import { HocuspocusProvider, WebSocketStatus } from '@hocuspocus/provider';
import css from './style.css';
import { mountUi, type Me, type Texts } from './dom.ts';
import { DOC_NAME, pageName, type ThreadJson } from './view.ts';


export function start(o: { base: string; me: Me; texts: Texts; bars: HTMLElement[] }): void {
  const name = pageName(location.pathname, o.base);
  if (!DOC_NAME.test(name)) return;
  const style = document.createElement('style'); style.textContent = css; document.head.append(style);
  const waiting = new Map<string, (r: any) => void>();
  let n = 0;
  const settleAll = (error: string) => { for (const [, r] of waiting) r({ ok: false, error }); waiting.clear(); };
  const offline = () => { ui.setOnline(false); settleAll('offline'); };
  const url = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${o.base}_comments`;
  const provider = new HocuspocusProvider({
    url, name, token: 'cookie',   // the session is the HttpOnly cookie; the token only makes the provider authenticate
    onStateless: ({ payload }) => {
      try { const m = JSON.parse(payload); waiting.get(m.rid)?.(m); waiting.delete(m.rid); } catch { /* not ours */ }
    },
    // online only once the session is accepted and the page is synced: an open socket is not yet a reader
    onStatus: ({ status }) => { if (status !== WebSocketStatus.Connected) offline(); },
    onAuthenticated: () => ui.setOnline(true),   // every (re)connection: synced fires only on the first
    onSynced: () => ui.setOnline(true),
    onAuthenticationFailed: offline,
    onDisconnect: offline,
    onClose: offline,
  });
  const ui = mountUi(o.bars, o.me, o.texts, (op) => new Promise((resolve) => {
    const rid = `r${++n}`;
    const timer = setTimeout(() => { waiting.delete(rid); resolve({ ok: false, error: 'timeout' }); }, 15_000);
    waiting.set(rid, (r) => { clearTimeout(timer); resolve(r); });
    provider.sendStateless(JSON.stringify({ rid, ...op }));
  }));
  const threads = provider.document.getMap('threads');
  const render = () => ui.render(threads.toJSON() as Record<string, ThreadJson>);
  threads.observeDeep(render);
  render();
}
