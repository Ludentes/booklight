// What the drawer shows, without the DOM (comments design, *In the book's pages*): a page's threads grouped as the
// general thread, open threads in page order, resolved ones, and those whose anchor is no longer on the page.
export type Author = { id: string; name: string; role: 'member' | 'admin' | 'guest' };
export type CommentJson = {
  id: string; author: Author; at: string; text?: string; edited_at?: string;
  hidden_by?: { id: string; name: string }; hidden_at?: string;
  fp?: string;   // what its anchor said when it was written (comments design, *When the book changes*)
};
export type ThreadJson = {
  anchor: { kind: 'element' | 'page'; key: string; label: string };
  comments: CommentJson[];
  resolved?: { by: { id: string; name: string }; at: string };
  moved_from?: { page: string; key: string };   // set when the service re-anchored it
  from?: string;   // the page it was on, when that page is gone and it went to the index
};
export type Thread = ThreadJson & { id: string };
export type Groups = { general: Thread | null; open: Thread[]; resolved: Thread[]; orphans: Thread[] };

export function groupThreads(threads: Record<string, ThreadJson>, anchorsOnPage: string[]): Groups {
  const order = new Map(anchorsOnPage.map((k, i) => [k, i]));
  const g: Groups = { general: null, open: [], resolved: [], orphans: [] };
  for (const [id, t] of Object.entries(threads)) {
    const th = { id, ...t };
    const onPage = !t.from && (t.anchor.kind === 'page' || order.has(t.anchor.key));   // from: a removed page's thread, never this page's
    if (!onPage) g.orphans.push(th);
    else if (t.resolved) g.resolved.push(th);
    else if (t.anchor.kind === 'page' && !g.general) g.general = th;
    else g.open.push(th);
  }
  const pos = (t: Thread) => order.get(t.anchor.key) ?? -1;
  g.open.sort((a, b) => pos(a) - pos(b));
  g.resolved.sort((a, b) => pos(a) - pos(b));
  return g;
}

// A comment's anchor changed since it was written: both prints known and different.
export const isChanged = (c: CommentJson, current: string | undefined): boolean => !!c.fp && !!current && c.fp !== current;

// One badge per anchor: the comments of its open threads (threads re-anchored onto one place stay apart, counted together).
export function badgeCounts(threads: Record<string, ThreadJson>): Map<string, number> {
  const m = new Map<string, number>();
  for (const t of Object.values(threads))
    if (!t.resolved && t.anchor.kind === 'element' && !t.from) m.set(t.anchor.key, (m.get(t.anchor.key) ?? 0) + t.comments.length);
  return m;
}

// The draft a form keeps across redraws: a reply belongs to its thread (threads re-anchored onto one place stay apart),
// the form that starts a thread to its anchor.
export const draftKey = (th: { id: string } | null, key: string): string => (th ? `reply:${th.id}` : `new:${key}`);

export const authorLabel = (a: Author, guestWord: string): string => (a.role === 'guest' ? `${a.name} (${guestWord})` : a.name);

export const commentCount = (threads: Record<string, ThreadJson>): number =>
  Object.values(threads).reduce((n, t) => n + (t.resolved ? 0 : t.comments.length), 0);

export const DOC_NAME = /^[a-z0-9][a-z0-9/_-]{0,199}$/;

// The page's document name: its path under the base, without slashes or a trailing index.html; the base is `index`.
export function pageName(pathname: string, base: string): string {
  let rest = pathname.startsWith(base) ? pathname.slice(base.length) : pathname;
  try { rest = decodeURIComponent(rest); } catch { /* keep it raw: the name check refuses it */ }
  rest = rest.replace(/(^|\/)index\.html$/, '').replace(/^\/+|\/+$/g, '');
  return rest === '' ? 'index' : rest;
}
