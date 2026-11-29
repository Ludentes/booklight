// The comment bar's behaviour on a book page (comments design, *In the book's pages*): anchors, comment mode, badges
// and the drawer. Every text a reader wrote is set with textContent; nothing here parses HTML.
import { authorLabel, badgeCounts, commentCount, draftKey, groupThreads, isChanged, type CommentJson, type Thread, type ThreadJson } from './view.ts';

export type Me = { id: string; name: string; role: 'member' | 'admin' | 'guest' };
export type Texts = Record<string, string>;
export type Ui = {
  render(threads: Record<string, ThreadJson>): void;
  setOnline(on: boolean): void;
  showError(error: string): void;
};
export type Send = (op: Record<string, unknown>) => Promise<{ ok: boolean; error?: string; text?: string }>;

const NAME_KEY = 'booklight-comments-name';
const fill = (s: string, vars: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls = '', text = ''): HTMLElementTagNameMap[K] => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
};
const storedName = (): string => { try { return localStorage.getItem(NAME_KEY) ?? ''; } catch { return ''; } };
const keepName = (n: string) => { try { localStorage.setItem(NAME_KEY, n); } catch { /* private window: ask again */ } };

// The page's anchors: the text sections (section.step[data-step]) and the diagram elements with the same keys. A
// scheme node drawing several routes carries data-refs as well; its own key is its data-step.
type Anchor = { key: string; label: string };
// a heading's text without the badges drawn into it
const headingText = (h: HTMLElement) =>
  [...h.childNodes].filter((n) => !(n instanceof Element && n.classList.contains('bl-badge'))).map((n) => n.textContent ?? '').join('').replace(/\s+/g, ' ').trim();
function anchorsOnPage(): Anchor[] {
  const seen = new Map<string, string>();
  for (const s of document.querySelectorAll<HTMLElement>('section.step[data-step]')) {
    const h = s.querySelector<HTMLElement>('h2, h3, h4');
    if (!seen.has(s.dataset.step!)) seen.set(s.dataset.step!, h ? headingText(h) : s.dataset.step!);
  }
  for (const e of document.querySelectorAll<SVGElement | HTMLElement>('.diagram-pane [data-step]')) {
    const k = e.dataset.step!;
    if (!seen.has(k)) seen.set(k, (e.querySelector('title')?.textContent ?? e.textContent ?? k).trim().slice(0, 200));
  }
  return [...seen].map(([key, label]) => ({ key, label }));
}
const headingOf = (key: string) =>
  document.querySelector<HTMLElement>(`section.step[data-step="${CSS.escape(key)}"]`)?.querySelector<HTMLElement>('h2, h3, h4') ?? null;
// the section's print, as this build printed it (data-fp)
const anchorPrint = (key: string) =>
  document.querySelector<HTMLElement>(`section.step[data-step="${CSS.escape(key)}"]`)?.dataset.fp;
const elementsOf = (key: string) =>
  Array.from(document.querySelectorAll<SVGGraphicsElement>(`.diagram-pane [data-step="${CSS.escape(key)}"]`));

export function mountUi(bars: HTMLElement[], me: Me, texts: Texts, send: Send): Ui {
  const T = (k: string, vars: Record<string, string | number> = {}) => fill(texts[k] ?? k, vars);
  // the bar is drawn twice by Starlight (header, and the menu on narrow screens): every copy is driven
  const all = <E extends Element>(sel: string) => bars.flatMap((b) => Array.from(b.querySelectorAll<E>(sel)));
  const countBtns = all<HTMLButtonElement>('.bl-comments-count'), modeBtns = all<HTMLButtonElement>('.bl-comments-mode');
  const offlines = all<HTMLElement>('.bl-comments-offline');
  for (const c of all<HTMLElement>('.bl-comments')) c.hidden = false;

  const drawer = el('aside', 'bl-drawer');
  drawer.hidden = true;
  drawer.setAttribute('aria-label', T('comments.title'));
  document.body.append(drawer);

  let threads: Record<string, ThreadJson> = {};
  let view: { kind: 'list' } | { kind: 'thread'; key: string; label: string } | null = null;
  let online = false, error = '';
  let mode = false;
  const hiddenTexts = new Map<string, string>();
  const asked = new Set<string>();
  const opids = new Map<string, string>();   // draft → the id of its submission: a retry of the same draft is the same op   // show-hidden requests made: one per comment and hiding, never again on a redraw
  const drafts = new Map<string, string>();
  const editing = new Set<string>();   // what a reader is typing survives redraws from others' comments

  const openThreadsFor = (key: string): Thread[] =>
    Object.entries(threads).filter(([, t]) => t.anchor.key === key && !t.resolved && !t.from).map(([id, t]) => ({ id, ...t }));
  const fpFor = (key: string) => (key === 'page' ? undefined : anchorPrint(key));
  const withFp = (key: string, op: Record<string, unknown>) => { const fp = fpFor(key); return fp ? { ...op, fp } : op; };
  const open = (v: typeof view) => { view = v; error = ''; draw(); };
  const isMine = (c: CommentJson) => c.author.id === me.id;

  // comment mode: a click on an anchor opens its thread instead of jumping to its text
  const setMode = (on: boolean) => {
    mode = on;
    for (const b of modeBtns) b.setAttribute('aria-pressed', String(on));
    document.documentElement.classList.toggle('bl-comment-mode', on);
  };
  for (const b of modeBtns) b.addEventListener('click', () => setMode(!mode));
  for (const b of countBtns) b.addEventListener('click', () => (view?.kind === 'list' && !drawer.hidden ? close() : open({ kind: 'list' })));
  document.addEventListener('click', (ev) => {
    if (!mode) return;
    const t = ev.target as Element;
    if (t.closest('.bl-drawer, .bl-auth')) return;
    const inPane = t.closest<SVGElement | HTMLElement>('.diagram-pane [data-step]');
    const heading = t.closest('section.step[data-step] :is(h2, h3, h4)');
    const key = inPane?.dataset.step ?? heading?.closest<HTMLElement>('section.step')?.dataset.step;
    if (!key) return;
    ev.preventDefault(); ev.stopPropagation();
    open({ kind: 'thread', key, label: anchorsOnPage().find((a) => a.key === key)?.label ?? key });
  }, true);
  const close = () => { view = null; drawer.hidden = true; };

  // badges: one per anchor with an open thread, beside its heading and on each of its diagram elements
  const SVG = 'http://www.w3.org/2000/svg';
  const drawBadges = () => {
    document.querySelectorAll('.bl-badge').forEach((b) => b.remove());
    const firstOf = new Map<string, [string, ThreadJson]>();
    for (const [id, t] of Object.entries(threads)) if (!t.resolved && t.anchor.kind === 'element' && !t.from && !firstOf.has(t.anchor.key)) firstOf.set(t.anchor.key, [id, t]);
    for (const [key, n] of badgeCounts(threads)) {
      const [id, t] = firstOf.get(key)!;
      const go = () => open({ kind: 'thread', key: t.anchor.key, label: t.anchor.label });
      const h = headingOf(t.anchor.key);
      if (h) {
        const b = el('button', 'bl-badge', String(n));
        b.type = 'button'; b.dataset.thread = id; b.title = T('comments.button', { n });
        b.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); go(); });
        h.append(b);
      }
      for (const e of elementsOf(t.anchor.key)) {
        let box: DOMRect;
        try { box = e.getBBox(); } catch { continue; }
        if (!box.width && !box.height) continue;   // a hidden view: drawn again when shown
        const m = e.transform?.baseVal?.consolidate()?.matrix;
        const x = box.x + box.width, y = box.y;
        const px = m ? m.a * x + m.c * y + m.e : x, py = m ? m.b * x + m.d * y + m.f : y;
        const g = document.createElementNS(SVG, 'g');
        g.setAttribute('class', 'bl-badge'); g.setAttribute('data-thread', id);
        g.setAttribute('transform', `translate(${px} ${py})`);
        const c = document.createElementNS(SVG, 'circle'); c.setAttribute('r', '11');
        const tx = document.createElementNS(SVG, 'text'); tx.setAttribute('text-anchor', 'middle'); tx.setAttribute('dy', '4');
        tx.textContent = String(n);
        g.append(c, tx);
        g.addEventListener('click', (ev) => { ev.preventDefault(); ev.stopPropagation(); go(); });
        e.parentNode?.insertBefore(g, e.nextSibling);
      }
    }
  };
  for (const v of document.querySelectorAll('.diagram-view'))
    new MutationObserver(() => drawBadges()).observe(v, { attributes: true, attributeFilter: ['hidden'] });

  // the drawer
  const act = async (op: Record<string, unknown>) => {
    const r = await send(op);
    error = r.ok ? '' : T('comments.error', { error: r.error ?? '?' });
    draw();
    return r;
  };
  const composer = (submit: (text: string, name: string | undefined, opid: string) => Promise<{ ok: boolean }>, label: string, draft: string, initial = '') => {
    const f = el('form', 'bl-compose');
    let nameIn: HTMLInputElement | null = null;
    if (me.role === 'guest') {
      nameIn = el('input'); nameIn.placeholder = T('comments.your_name'); nameIn.maxLength = 60; nameIn.value = storedName();
      nameIn.required = true; f.append(nameIn);
    }
    const ta = el('textarea'); ta.maxLength = 4000; ta.required = true; ta.rows = 3;
    ta.value = drafts.get(draft) ?? initial;
    ta.addEventListener('input', () => { drafts.set(draft, ta.value); opids.delete(draft); });
    const b = el('button', '', label); b.type = 'submit';
    f.append(ta, b);
    for (const c of [ta, b, nameIn]) if (c) c.disabled = !online;
    f.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = nameIn?.value.trim();
      if (name) keepName(name);
      const opid = opids.get(draft) ?? crypto.getRandomValues(new Uint8Array(12)).reduce((s, b) => s + b.toString(16).padStart(2, '0'), '');
      opids.set(draft, opid);
      const res = await submit(ta.value, name, opid);
      if (res.ok) { drafts.delete(draft); editing.delete(draft); opids.delete(draft); draw(); }
    });
    return f;
  };
  const commentEl = (th: Thread, c: CommentJson) => {
    const li = el('li', 'bl-comment');
    const head = el('div', 'bl-comment-head');
    head.append(el('strong', '', authorLabel(c.author, T('auth.guest'))), el('time', '', new Date(c.at).toLocaleString()));
    li.append(head);
    const ref = { thread: th.id, comment: c.id };
    if (th.anchor.kind === 'element' && !th.from && isChanged(c, anchorPrint(th.anchor.key))) li.append(el('p', 'bl-changed', T('comments.changed')));
    if (c.text !== undefined) li.append(el('p', 'bl-comment-text', c.text));
    else {
      li.append(el('p', 'bl-comment-hidden', T('comments.hidden', { name: c.hidden_by?.name ?? '' })));
      if (me.role === 'admin') {
        const known = hiddenTexts.get(c.id);
        if (known !== undefined) li.append(el('p', 'bl-comment-text bl-was-hidden', known));
        else if (online && !asked.has(`${c.id}@${c.hidden_at}`)) {
          asked.add(`${c.id}@${c.hidden_at}`);
          void send({ op: 'show-hidden', ...ref }).then((r) => {
            if (r.ok && r.text !== undefined) { hiddenTexts.set(c.id, r.text); draw(); } else asked.delete(`${c.id}@${c.hidden_at}`);
          });
        }
      }
    }
    const tools = el('div', 'bl-tools');
    const tool = (label: string, fn: () => void) => { const b = el('button', '', label); b.type = 'button'; b.disabled = !online; b.addEventListener('click', fn); tools.append(b); };
    const ek = `edit:${c.id}`;
    if (c.text !== undefined && isMine(c) && editing.has(ek))
      li.querySelector('.bl-comment-text')?.replaceWith(composer((text, name, opid) => act(th.from ? { op: 'edit', ...ref, text, name, opid } : withFp(th.anchor.key, { op: 'edit', ...ref, text, name, opid })), T('comments.save'), ek, c.text));
    else if (c.text !== undefined && isMine(c)) tool(T('comments.edit'), () => { editing.add(ek); draw(); });
    if (c.text !== undefined && (isMine(c) || me.role === 'admin')) tool(T('comments.hide'), () => void act({ op: 'hide', ...ref }));
    if (c.text === undefined && me.role === 'admin') tool(T('comments.unhide'), () => { hiddenTexts.delete(c.id); void act({ op: 'unhide', ...ref }); });
    if (tools.childElementCount) li.append(tools);
    return li;
  };
  const threadEl = (th: Thread | null, key: string, stored: string) => {
    // headed by the anchor as this build prints it (a renumbered step shows its new number); the stored label otherwise
    const label = key === 'page' || th?.from ? stored : anchorsOnPage().find((a) => a.key === key)?.label ?? stored;
    const box = el('section', 'bl-thread');
    if (th) box.dataset.thread = th.id;
    box.append(el('h3', '', key === 'page' ? T('comments.general') : label));
    if (th?.from) box.append(el('p', 'bl-was-on', T('comments.was_on', { page: th.from })));
    if (th) {
      const ul = el('ul', 'bl-comments-list');
      for (const c of th.comments) ul.append(commentEl(th, c));
      box.append(ul);
      if (me.role !== 'guest') {
        const b = el('button', 'bl-resolve', th.resolved ? T('comments.reopen') : T('comments.resolve'));
        b.type = 'button'; b.disabled = !online;
        b.addEventListener('click', () => void act({ op: th.resolved ? 'reopen' : 'resolve', thread: th.id }));
        box.append(b);
      }
    }
    if (!th?.resolved) {
      const anchor = { kind: key === 'page' ? 'page' : 'element', key, label };
      box.append(composer((text, name, opid) => (th?.from ? act({ op: 'reply', thread: th.id, text, name, opid }) : act(withFp(key, th ? { op: 'reply', thread: th.id, text, name, opid } : { op: 'add', anchor, text, name, opid }))),
                          th ? T('comments.reply') : T('comments.add'), draftKey(th, key)));
    }
    return box;
  };
  const draw = () => {
    for (const b of countBtns) b.textContent = T('comments.button', { n: commentCount(threads) });
    for (const o of offlines) o.hidden = online;
    drawBadges();
    if (!view) return;
    drawer.replaceChildren();
    drawer.dataset.view = view.kind;
    const top = el('div', 'bl-drawer-top');
    const x = el('button', 'bl-close', T('comments.close')); x.type = 'button'; x.addEventListener('click', close);
    top.append(el('strong', '', T('comments.title')), x);
    drawer.append(top);
    if (error) drawer.append(el('p', 'bl-error', error));
    if (!online) drawer.append(el('p', 'bl-offline-note', T('comments.offline')));
    if (view.kind === 'thread') {
      const v = view;
      const here = openThreadsFor(v.key);   // more than one when the service re-anchored threads onto this place
      const all = Object.entries(threads).filter(([, t]) => t.anchor.key === v.key && t.resolved).map(([id, t]) => ({ id, ...t }));
      if (!here.length) drawer.append(threadEl(null, v.key, v.label));
      for (const th of here) drawer.append(threadEl(th, v.key, th.anchor.label));
      if (all.length) {
        const d = el('details', 'bl-resolved'); d.append(el('summary', '', T('comments.resolved')));
        for (const r of all) d.append(threadEl(r, r.anchor.key, r.anchor.label));
        drawer.append(d);
      }
    } else {
      const g = groupThreads(threads, anchorsOnPage().map((a) => a.key));
      drawer.append(threadEl(g.general, 'page', T('comments.general')));
      for (const t of g.open) drawer.append(threadEl(t, t.anchor.key, t.anchor.label));
      if (g.orphans.length) {
        drawer.append(el('h3', 'bl-group', T('comments.orphans')));
        for (const t of g.orphans) drawer.append(threadEl(t, t.anchor.key, t.anchor.label));
      }
      if (g.resolved.length) {
        const d = el('details', 'bl-resolved'); d.append(el('summary', '', T('comments.resolved')));
        for (const t of g.resolved) d.append(threadEl(t, t.anchor.key, t.anchor.label));
        drawer.append(d);
      }
    }
    drawer.hidden = false;
  };

  return {
    render(next) { threads = next; draw(); },
    setOnline(on) { online = on; draw(); },
    showError(e) { error = T('comments.error', { error: e }); draw(); },
  };
}
