// Drag to pan a scroll box with the mouse.
// A press that moves more than 4 px pans and swallows the click that follows; a press that doesn't is an ordinary
// click. Touch and pen keep the browser's own scrolling. `vertical`: 'self' scrolls the box both ways; 'window'
// scrolls the box sideways and the page up and down (a box that only scrolls sideways).
export function dragPan(box: HTMLElement, vertical: 'self' | 'window' = 'self'): void {
  let x0 = 0, y0 = 0, l0 = 0, t0 = 0, down = false, moved = false;
  box.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || e.pointerType !== 'mouse') return;
    down = true; moved = false; x0 = e.clientX; y0 = e.clientY;
    l0 = box.scrollLeft; t0 = vertical === 'self' ? box.scrollTop : window.scrollY;
    e.preventDefault();   // no text selection, no native drag of a link
  });
  window.addEventListener('pointermove', (e) => {
    if (!down) return;
    const dx = e.clientX - x0, dy = e.clientY - y0;
    if (!moved && Math.abs(dx) + Math.abs(dy) > 4) { moved = true; box.classList.add('is-panning'); }
    if (!moved) return;
    box.scrollLeft = l0 - dx;
    if (vertical === 'self') box.scrollTop = t0 - dy; else window.scrollTo(window.scrollX, t0 - dy);
  });
  window.addEventListener('pointerup', () => { down = false; box.classList.remove('is-panning'); });
  box.addEventListener('click', (e) => { if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; } }, true);
}
