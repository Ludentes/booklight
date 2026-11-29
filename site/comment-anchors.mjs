// The anchor map (comments design, *When the book changes*): every page's step and scheme sections with their prints,
// read from the built files, and the hand-written moves of comment-moves.tsv. The comments service reads it at start.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

const PAGE = /^[a-z0-9][a-z0-9/_-]{0,199}$/, KEY = /^[\p{Ll}\p{Nd}][\p{Ll}\p{Nd}:_-]{0,99}$/u, PRINT = /^[0-9a-f]{12}$/;
const fail = (n, why) => { throw new Error(`comment-moves.tsv:${n}: ${why}`); };
const place = (n, s) => {
  const [page, key, extra] = s.split('#');
  if (extra !== undefined || !PAGE.test(page) || (key !== undefined && !KEY.test(key))) fail(n, `not a page or page#key: ${s}`);
  return key === undefined ? { page } : { page, key };
};

export function parseMoves(text) {
  const out = [], seen = new Set();
  text.split('\n').forEach((raw, i) => {
    const n = i + 1, line = raw.replace(/\r$/, '');
    if (line.trim() === '' || line.startsWith('#')) return;
    const cols = line.split('\t');
    if (cols.length !== 2) fail(n, 'expected <from> tab <to>');
    const from = place(n, cols[0].trim()), to = place(n, cols[1].trim());
    if (('key' in from) !== ('key' in to)) fail(n, 'both sides page, or both page#key');
    const id = `${from.page}#${from.key ?? ''}`;
    if (seen.has(id)) fail(n, `a second line moves ${cols[0].trim()}`);
    seen.add(id); out.push({ from, to });
  });
  return out;
}

const pageName = (rel) => {
  const p = rel.split(sep).join('/').replace(/(^|\/)index\.html$/, '');
  return p === '' ? 'index' : p;
};
const attr = (tag, name) => tag.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1];

export function anchorMap(distDir, movesText) {
  const pages = {};
  const walk = (dir) => {
    for (const f of readdirSync(dir)) {
      const p = join(dir, f);
      if (statSync(p).isDirectory()) { if (!f.startsWith('_') && f !== 'pagefind') walk(p); continue; }
      if (f !== 'index.html') continue;
      const name = pageName(relative(distDir, p));
      if (!PAGE.test(name)) continue;
      pages[name] ??= {};   // a page with no step sections is still a page: its general thread stays
      for (const [tag] of readFileSync(p, 'utf8').matchAll(/<section\b[^>]*\bdata-step="[^"]*"[^>]*>/g)) {
        const key = attr(tag, 'data-step'), fp = attr(tag, 'data-fp'), lp = attr(tag, 'data-lp');
        if (!KEY.test(key ?? '') || !PRINT.test(fp ?? '') || !PRINT.test(lp ?? '')) continue;
        (pages[name] ??= {})[key] = { fp, lp };
      }
    }
  };
  walk(distDir);
  const moves = movesText === null ? [] : parseMoves(movesText);
  moves.forEach((m, i) => {
    const ok = m.to.key === undefined ? m.to.page in pages : !!pages[m.to.page]?.[m.to.key];
    if (!ok) fail(lineOf(movesText, i), `${m.to.page}${m.to.key ? '#' + m.to.key : ''} is not in this build`);
  });
  return { version: 1, pages, moves };
}
// the file line of the i-th move (skipping comments and blanks)
function lineOf(text, i) {
  let k = -1;
  const lines = text.split('\n');
  for (let j = 0; j < lines.length; j++) {
    const l = lines[j].replace(/\r$/, '');
    if (l.trim() === '' || l.startsWith('#')) continue;
    if (++k === i) return j + 1;
  }
  return lines.length;
}
