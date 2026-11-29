// The op model (comments design, *Data model* and *The service*): every write a reader can make to a page's comments,
// checked against the reader's identity and applied to the page's Y.Doc in one transaction. Browsers never write the
// document themselves; the server runs this and only this.
import { randomBytes } from 'node:crypto';
import * as Y from 'yjs';

export type Actor = { id: string; name: string; role: 'member' | 'admin' | 'guest' };
export type Anchor = { kind: 'element' | 'page'; key: string; label: string };
export type Op =
  | { op: 'add'; anchor: Anchor; text: string; name?: string; fp?: string }
  | { op: 'reply'; thread: string; text: string; name?: string; fp?: string }
  | { op: 'edit'; thread: string; comment: string; text: string; name?: string; fp?: string }
  | { op: 'hide' | 'unhide'; thread: string; comment: string }
  | { op: 'resolve' | 'reopen'; thread: string }
  | { op: 'show-hidden'; thread: string; comment: string };
// What the server keeps beside the document: hidden texts and earlier wordings, which readers never receive.
export type Side = {
  saveHidden(comment: string, text: string): void;
  takeHidden(comment: string): string | null;
  peekHidden(comment: string): string | null;
  saveEdit(comment: string, text: string, at: string): void;
};
export type Result = { ok: true; thread?: string; comment?: string; text?: string } | { ok: false; error: string };

export const MAX_TEXT = 4000, MAX_NAME = 60, MAX_LABEL = 200, MAX_COMMENTS = 2000;
// lowercase letters of any script: a content project's keys may be in its own («δ4-1»)
const KEY = /^[\p{Ll}\p{Nd}][\p{Ll}\p{Nd}:_-]{0,99}$/u;
// the anchor's data-fp when the comment was written (comments design, *When the book changes*)
const FP = /^[0-9a-f]{12}$/;
const newId = () => randomBytes(16).toString('base64url');
const fail = (error: string): Result => ({ ok: false, error });

const str = (v: unknown): v is string => typeof v === 'string';
const FIELDS: Record<Op['op'], string[]> = {
  add: ['text'], reply: ['thread', 'text'], edit: ['thread', 'comment', 'text'], hide: ['thread', 'comment'],
  unhide: ['thread', 'comment'], resolve: ['thread'], reopen: ['thread'], 'show-hidden': ['thread', 'comment'],
};

// A stateless message's payload, `{rid, op, ...fields}`. Only the shape is checked here; the values in applyOp.
const OPID = /^[A-Za-z0-9_-]{1,64}$/;
// opid: the client's id for one submission, the same on a retry (the server answers a retry from the log).
export function parseOp(payload: string): { op: Op; rid: string; opid?: string } | { error: string; rid?: string } {
  let m: any;
  try { m = JSON.parse(payload); } catch { return { error: 'bad-op' }; }
  if (!m || typeof m !== 'object' || Array.isArray(m)) return { error: 'bad-op' };
  const rid = str(m.rid) && m.rid.length <= 64 ? m.rid : undefined;
  const bad = rid === undefined ? { error: 'bad-op' } : { error: 'bad-op', rid };
  const fields = Object.hasOwn(FIELDS, m.op) ? FIELDS[m.op as Op['op']] : null;
  if (!rid || !fields || !fields.every((f) => str(m[f]))) return bad;
  if (m.name !== undefined && !str(m.name)) return bad;
  if (m.opid !== undefined && !(str(m.opid) && OPID.test(m.opid))) return bad;
  if (m.fp !== undefined && !(str(m.fp) && FP.test(m.fp))) return rid === undefined ? { error: 'bad-fp' } : { error: 'bad-fp', rid };
  const op: any = { op: m.op };
  for (const f of fields) op[f] = m[f];
  if (m.name !== undefined && (m.op === 'add' || m.op === 'reply' || m.op === 'edit')) op.name = m.name;
  if (m.fp !== undefined && (m.op === 'add' || m.op === 'reply' || m.op === 'edit')) op.fp = m.fp;
  if (m.op === 'add') {
    const a = m.anchor;
    if (!a || typeof a !== 'object' || !str(a.kind) || !str(a.key) || !str(a.label)) return bad;
    op.anchor = { kind: a.kind, key: a.key, label: a.label };
  }
  return m.opid === undefined ? { rid, op } : { rid, op, opid: m.opid };
}

const threadsOf = (doc: Y.Doc) => doc.getMap<Y.Map<unknown>>('threads');
const commentsOf = (t: Y.Map<unknown>) => t.get('comments') as Y.Array<Y.Map<unknown>>;
const findComment = (t: Y.Map<unknown>, id: string) => commentsOf(t).toArray().find((c) => c.get('id') === id);
const countComments = (doc: Y.Doc) => {
  let n = 0;
  threadsOf(doc).forEach((t) => { n += commentsOf(t).length; });
  return n;
};
const cleanText = (v: string) => { const t = v.trim(); return t.length >= 1 && t.length <= MAX_TEXT ? t : null; };

function author(op: { name?: string }, who: Actor): Actor | null {
  if (who.role !== 'guest') return { id: who.id, name: who.name, role: who.role };
  const name = (op.name ?? '').trim();
  return name.length >= 1 && name.length <= MAX_NAME ? { id: who.id, name, role: 'guest' } : null;
}
function newComment(text: string, by: Actor, now: string) {
  const c = new Y.Map<unknown>();
  const id = newId();
  for (const [k, v] of Object.entries({ id, author: by, at: now, text })) c.set(k, v);
  return { c, id };
}

export function applyOp(doc: Y.Doc, op: Op, who: Actor, side: Side, now: string): Result {
  let result: Result = fail('bad-op');
  doc.transact(() => { result = apply(doc, op, who, side, now); });
  return result;
}

function apply(doc: Y.Doc, op: Op, who: Actor, side: Side, now: string): Result {
  const threads = threadsOf(doc);
  const fp = 'fp' in op ? op.fp : undefined;
  if (fp !== undefined && !FP.test(fp)) return fail('bad-fp');
  if (op.op === 'add' || op.op === 'reply') {
    const text = cleanText(op.text);
    if (text === null) return fail('bad-text');
    const by = author(op, who);
    if (!by) return fail('bad-name');
    let tid: string, thread: Y.Map<unknown> | undefined;
    if (op.op === 'add') {
      const a = op.anchor;
      const okKind = a.kind === 'page' ? a.key === 'page' : a.kind === 'element' && KEY.test(a.key);
      if (!okKind) return fail('bad-anchor');
      if (countComments(doc) >= MAX_COMMENTS) return fail('page-full');
      for (const [id, t] of threads.entries()) {
        const ta = t.get('anchor') as Anchor;
        if (ta.kind === a.kind && ta.key === a.key && !t.has('resolved')) { tid = id; thread = t; break; }
      }
      if (!thread) {
        tid = newId(); thread = new Y.Map<unknown>();
        thread.set('anchor', { kind: a.kind, key: a.key, label: a.label.slice(0, MAX_LABEL) });
        thread.set('comments', new Y.Array<Y.Map<unknown>>());
        threads.set(tid, thread);
      }
    } else {
      thread = threads.get(op.thread);
      if (!thread) return fail('no-thread');
      if (countComments(doc) >= MAX_COMMENTS) return fail('page-full');
      tid = op.thread;
    }
    const { c, id } = newComment(text, by, now);
    if (fp !== undefined) c.set('fp', fp);
    commentsOf(thread).push([c]);
    return { ok: true, thread: tid!, comment: id };
  }

  const thread = threads.get(op.thread);
  if (!thread) return fail('no-thread');
  if (op.op === 'resolve' || op.op === 'reopen') {
    if (who.role === 'guest') return fail('forbidden');
    if (op.op === 'resolve') thread.set('resolved', { by: { id: who.id, name: who.name }, at: now });
    else thread.delete('resolved');
    return { ok: true, thread: op.thread };
  }

  const cop = op as Extract<Op, { comment: string }>;
  const c = findComment(thread, cop.comment);
  if (!c) return fail('no-comment');
  const by = c.get('author') as Actor;
  const ref = { ok: true as const, thread: op.thread, comment: cop.comment };
  if (cop.op === 'edit') {
    if (by.id !== who.id || !c.has('text')) return fail('forbidden');
    const text = cleanText(cop.text);
    if (text === null) return fail('bad-text');
    side.saveEdit(cop.comment, c.get('text') as string, now);
    c.set('text', text); c.set('edited_at', now);
    if (fp !== undefined) c.set('fp', fp);
    return ref;
  }
  if (op.op === 'hide') {
    if (by.id !== who.id && who.role !== 'admin') return fail('forbidden');
    if (!c.has('text')) return ref;
    side.saveHidden(cop.comment, c.get('text') as string);
    c.delete('text');
    c.set('hidden_by', { id: who.id, name: by.id === who.id ? by.name : who.name }); c.set('hidden_at', now);
    return ref;
  }
  if (who.role !== 'admin') return fail('forbidden');
  if (op.op === 'show-hidden') {
    const text = side.peekHidden(cop.comment);
    return text === null ? fail('no-comment') : { ok: true, text };
  }
  // unhide
  if (c.has('text')) return ref;
  const text = side.takeHidden(cop.comment);
  if (text === null) return fail('no-comment');
  c.set('text', text); c.delete('hidden_by'); c.delete('hidden_at');
  return ref;
}

export function threadsJson(doc: Y.Doc): Record<string, unknown> {
  return threadsOf(doc).toJSON();
}
