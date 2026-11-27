import { dragPan } from './drag-pan';
// Scroll sync between the text sections (section.step[data-step]) and the diagram pane (any [data-step] inside it).
// Scrolling the text highlights the section's elements in the pane; clicking one scrolls the text to its section.
// A scheme node that draws two routes carries data-step (its first key) and data-refs (every key): any of its
// sections highlights it, a click goes to the first (design 2026-11-13).
export function initStepSync(): void {
  const pane = document.querySelector<HTMLElement>('.diagram-pane');
  if (!pane) return;
  const sections = Array.from(document.querySelectorAll<HTMLElement>('section.step[data-step]'));
  const views = Array.from(pane.querySelectorAll<HTMLElement>('.diagram-view'));
  const shown = () => views.find((v) => !v.hidden);
  let active = '';
  // a click on the pane pins its element until the smooth scroll settles: otherwise the observer below hands the
  // highlight to the next section when the clicked one is short or near the page end (client sheets, 20.11)
  let pinnedUntil = 0;

  const matches = (el: HTMLElement | SVGElement, id: string) =>
    el.dataset.step === id || (el.dataset.refs || '').split(' ').includes(id);

  const setActive = (id: string, force = false) => {
    if (id === active && !force) return;
    active = id;
    pane.querySelectorAll<SVGElement>('[data-step]').forEach((el) => {
      const on = matches(el, id);
      el.classList.toggle('is-active', on);
      el.classList.toggle('is-dim', !on);
    });
    const view = shown();
    const q = CSS.escape(id);
    const hit = view?.querySelector<SVGGraphicsElement>(`[data-step="${q}"], [data-refs~="${q}"]`);
    // a map box's label is a foreignObject sized 100% × 100%, so the link's own box spans the whole map:
    // aim at the box's shape instead (the sequence's tagged elements are shapes already)
    const target = hit?.querySelector<SVGGraphicsElement>('rect, ellipse, polygon, path') ?? hit;
    if (view && target) {
      const vr = view.getBoundingClientRect();
      const tr = target.getBoundingClientRect();
      view.scrollBy({ top: tr.top - vr.top - vr.height / 3, left: tr.left - vr.left - vr.width / 3, behavior: 'smooth' });
    }
  };

  if (sections.length > 0) {
    const io = new IntersectionObserver(
      (entries) => {
        if (performance.now() < pinnedUntil) return;
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (!visible[0]) return;
        const sec = visible[0].target as HTMLElement;
        // a process figure's commentary (Task 8b): its figure goes to the pane first
        if (sec.dataset.view && shown()?.dataset.view !== sec.dataset.view) showView(sec.dataset.view);
        setActive(sec.dataset.step!);
      },
      { rootMargin: '-20% 0px -60% 0px', threshold: 0 },
    );
    sections.forEach((s) => io.observe(s));
  }

  // zoom per view: sequences open at 50 % (drawn 2000–3500 px wide), everything else fit to the pane's width. A hidden
  // view has no width yet, so its fit waits until it is first shown. An <img> view zooms by its natural width.
  const zoom = new Map<HTMLElement, number>();
  const graphic = (v: HTMLElement) => v.querySelector<SVGSVGElement | HTMLImageElement>(':scope > svg, :scope > img');
  // mermaid SVGs say width="100%": a percentage is not a pixel width, so it falls through to the viewBox
  const pxWidth = (w: string | null) => (w && !w.trim().endsWith('%') ? parseFloat(w) : NaN);
  const natural = (g: SVGSVGElement | HTMLImageElement) =>
    g instanceof HTMLImageElement
      ? g.naturalWidth
      : pxWidth(g.getAttribute('width')) || g.viewBox.baseVal.width || g.getBoundingClientRect().width;
  const applyZoom = (v: HTMLElement, z: number) => {
    const g = graphic(v);
    if (!g || !natural(g)) return;
    const cx = (v.scrollLeft + v.clientWidth / 2) / Math.max(v.scrollWidth, 1), cy = (v.scrollTop + v.clientHeight / 2) / Math.max(v.scrollHeight, 1);
    z = Math.min(2, Math.max(0.05, z));
    zoom.set(v, z);
    g.style.width = `${natural(g) * z}px`;
    g.style.maxWidth = 'none';
    v.scrollLeft = cx * v.scrollWidth - v.clientWidth / 2;
    v.scrollTop = cy * v.scrollHeight - v.clientHeight / 2;
  };
  const fit = (v: HTMLElement) => {
    const g = graphic(v);
    if (g && natural(g) && v.clientWidth) applyZoom(v, Math.min(1, (v.clientWidth - 4) / natural(g)));
  };
  const initZoom = (v: HTMLElement) => {
    if (zoom.has(v) || v.hidden) return;
    const d = v.dataset.zoomDefault;
    if (d && d !== 'fit') applyZoom(v, parseFloat(d));
    else fit(v);
  };
  views.forEach((v) => {
    const img = v.querySelector<HTMLImageElement>(':scope > img');
    if (img && !img.complete) img.addEventListener('load', () => initZoom(v), { once: true });
    initZoom(v);
  });
  // entering or leaving full screen changes the pane's width: a view opened at «fit» refits (browser check 13.11)
  document.addEventListener('fullscreenchange', () => {
    const v = shown();
    if (v && v.dataset.zoomDefault !== '0.5') fit(v);
  });
  pane.querySelectorAll<HTMLButtonElement>('.diagram-zoom button').forEach((b) =>
    b.addEventListener('click', () => {
      const v = shown();
      if (!v) return;
      const z = zoom.get(v) ?? 1;
      if (b.dataset.zoom === 'in') applyZoom(v, z * 1.25);
      else if (b.dataset.zoom === 'out') applyZoom(v, z / 1.25);
      else { const g = graphic(v); if (g && natural(g)) applyZoom(v, (v.clientWidth - 4) / natural(g)); }
    }),
  );

  // drag to pan: the diagrams are larger than the pane both ways (shared helper)
  views.forEach((v) => dragPan(v));

  pane.addEventListener('click', (ev) => {
    const el = (ev.target as Element).closest<HTMLElement | SVGElement>('[data-step]');
    if (!el) return;
    ev.preventDefault();
    const id = (el as HTMLElement).dataset.step!;
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    history.replaceState(null, '', `#${id}`);
    pinnedUntil = performance.now() + 1500;
    setActive(id, true);
  });

  // switching views: tabs, the figures list, and the open-in-pane buttons in the text column
  const tabs = Array.from(pane.querySelectorAll<HTMLButtonElement>('.diagram-tabs button[data-view]'));
  const more = pane.querySelector<HTMLSelectElement>('.diagram-more');
  const showView = (id: string) => {
    if (!views.some((v) => v.dataset.view === id)) return;
    tabs.forEach((x) => x.setAttribute('aria-selected', String(x.dataset.view === id)));
    if (more) more.value = Array.from(more.options).some((o) => o.value === id) ? id : '';
    views.forEach((v) => (v.hidden = v.dataset.view !== id));
    const v = shown();
    if (v) initZoom(v);
    if (active) setActive(active, true);
  };
  tabs.forEach((b) => b.addEventListener('click', () => showView(b.dataset.view!)));
  more?.addEventListener('change', () => { if (more.value) showView(more.value); });
  document.querySelectorAll<HTMLButtonElement>('[data-open-view]').forEach((b) =>
    b.addEventListener('click', () => {
      showView(b.dataset.openView!);
      pane.scrollIntoView({ block: 'nearest' });
    }),
  );

  const fromHash = decodeURIComponent(location.hash.slice(1));
  if (fromHash) setActive(fromHash);
}
