// Section prints and the anchor map (comments updates plan, Task 1): what the build writes for the comments service.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { print, schemePrints, stepPrints, textOf } from '../../site/components/fingerprint.ts';
// @ts-ignore: plain JS module, no types
import { anchorMap, parseMoves } from '../../site/comment-anchors.mjs';

const STEP = { id: 'p3-4', label: 'P3:4', frm: 'Cook', to: 'Stove', text: 'Adds the zazharka', prose: 'With a spoon of vinegar.', prose_html: [] };

test('print is 12 hex and stable', () => {
  assert.match(print('a b'), /^[0-9a-f]{12}$/);
  assert.equal(print('a b'), print('  a \n b '));
  assert.notEqual(print('a b'), print('a c'));
});
test('a renumbered step keeps both prints', () => {
  const moved = { ...STEP, id: 'p3-5', label: 'P3:5' };
  assert.deepEqual(stepPrints(moved), stepPrints(STEP));
  assert.notEqual(stepPrints({ ...STEP, prose: 'Lemon juice.' }).fp, stepPrints(STEP).fp);
  assert.equal(stepPrints({ ...STEP, prose: 'Lemon juice.' }).lp, stepPrints(STEP).lp);
  assert.notEqual(stepPrints({ ...STEP, to: 'Pan' }).lp, stepPrints(STEP).lp);
});
test('prints read text, not markup', () => {
  assert.equal(textOf('<a href="x">A&amp;B</a>  c'), 'A&B c');
  const html = (href: string, text: string) => ({ ...STEP, prose: '', prose_html: [`See <a href="${href}">${text}</a>.`] });
  assert.equal(stepPrints(html('/a/', 'card 1')).fp, stepPrints(html('/b/', 'card 1')).fp);
  assert.notEqual(stepPrints(html('/a/', 'card 1')).fp, stepPrints(html('/a/', 'card 2')).fp);
  const box = { id: 'k-pass', label: 'K:pass', node_label: 'Pass to the hall', prose: '', prose_html: [] };
  assert.equal(schemePrints(box).fp, print('Pass to the hall'));   // no prose: the label alone (no placeholder)
});
test('parseMoves: two forms, comments and blanks skipped', () => {
  assert.deepEqual(parseMoves('# moves\n\nschemes/old\tschemes/new\nprocesses/3#p3-4\tprocesses/3#p3-9\n'), [
    { from: { page: 'schemes/old' }, to: { page: 'schemes/new' } },
    { from: { page: 'processes/3', key: 'p3-4' }, to: { page: 'processes/3', key: 'p3-9' } },
  ]);
});
test('parseMoves refuses a mixed pair, a malformed line and a second line with one from', () => {
  assert.throws(() => parseMoves('a#k\tb\n'), /comment-moves\.tsv:1: /);
  assert.throws(() => parseMoves('# x\nonly-one-column\n'), /comment-moves\.tsv:2: /);
  assert.throws(() => parseMoves('A\tb\n'), /comment-moves\.tsv:1: /);
  assert.throws(() => parseMoves('a\tb\na\tc\n'), /comment-moves\.tsv:2: /);
});
test('anchorMap lists pages and keys from the built files, and refuses a move into nothing', () => {
  const dist = mkdtempSync(join(tmpdir(), 'booklight-anchors-'));
  const page = (rel: string, html: string) => { mkdirSync(join(dist, rel), { recursive: true }); writeFileSync(join(dist, rel, 'index.html'), html); };
  writeFileSync(join(dist, 'index.html'), '<section class="step" id="x-1" data-step="x-1" data-lp="aaaaaaaaaaaa" data-fp="bbbbbbbbbbbb"></section>');
  page('schemes/k', '<section class="step scheme-section" id="k-pass" data-step="k-pass" data-view="v" data-lp="111111111111" data-fp="222222222222">');
  page('glossary', '<p>no sections</p>');
  const map = anchorMap(dist, 'schemes/old#k-x\tschemes/k#k-pass\n');
  assert.deepEqual(map.pages, { index: { 'x-1': { fp: 'bbbbbbbbbbbb', lp: 'aaaaaaaaaaaa' } },
                                'schemes/k': { 'k-pass': { fp: '222222222222', lp: '111111111111' } }, glossary: {} });   // F1
  assert.equal(map.version, 1); assert.equal(map.moves.length, 1);
  assert.throws(() => anchorMap(dist, 'schemes/old\tschemes/gone\n'), /comment-moves\.tsv:1: .*schemes\/gone/);
  assert.throws(() => anchorMap(dist, 'schemes/old#a\tschemes/k#k-nope\n'), /comment-moves\.tsv:1: /);
  assert.deepEqual(anchorMap(dist, null).moves, []);
});

test('test_unicode_keys: the map and the moves take keys in any lowercase script', () => {
  const dir = mkdtempSync(join(tmpdir(), 'booklight-anchors-u-'));
  mkdirSync(join(dir, 'processes/4'), { recursive: true });
  writeFileSync(join(dir, 'processes/4/index.html'), '<section class="step" id="δ4-1" data-step="δ4-1" data-lp="111111111111" data-fp="222222222222">');
  const map = anchorMap(dir, 'processes/4#δ4-1\tprocesses/4#δ4-1\n');
  assert.deepEqual(map.pages['processes/4'], { 'δ4-1': { fp: '222222222222', lp: '111111111111' } });
  assert.deepEqual(parseMoves('processes/4#δ4-2\tprocesses/4#δ4-3\n')[0].to, { page: 'processes/4', key: 'δ4-3' });
  assert.throws(() => parseMoves('processes/4#Δ4-2\tprocesses/4#δ4-3\n'), /comment-moves\.tsv:1: /);
});
