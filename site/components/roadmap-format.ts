// Shared formatting for every roadmap component . The generator emits codes; formatter(T)
// turns them into the catalogue's words. T is {locale, texts}: the whole catalogue on the server (engineTexts from
// @book-engine/texts), or the payload's few keys in a client script, so a client bundle never carries engine.json.
// Written without type annotations: tests/test_roadmap_format.py runs it in node beside bookengine/roadmap.py.
import { fmt, pluralForm } from '../texts-core';

export const formatter = (T) => {
  const t = (key, vars = {}) => {
    const v = T.texts[key];
    if (v === undefined) throw new Error(`book-engine: no text key ${key}`);
    return fmt(v, vars);
  };
  const tn = (key, n, vars = {}) => {
    const form = pluralForm(T.locale, n);
    const forms = T.texts[key];
    if (!forms || !(form in forms)) throw new Error(`book-engine: text ${key}: no plural form ${form}`);
    return fmt(forms[form], { ...vars, n });
  };
  // a size in the estimate unit (roadmap.pop) with the locale's plural; R5: our own estimate first, the by-client part only when above 0
  const pop = (n) => tn('roadmap.pop', n);
  const twoNumbers = (own, byClient) =>
    byClient > 0 ? t('roadmap.two_numbers', { own: pop(own), by_client: byClient }) : pop(own);
  // «01.12 – 20.01», or roadmap.no_date when there is no schedule row
  const range = (start, end) => {
    const a = ruDayMonth(start), b = ruDayMonth(end);
    return a && b ? `${a} – ${b}` : t('roadmap.no_date');
  };
  const RISK = { H: () => t('roadmap.risk_h'), M: () => t('roadmap.risk_m'), L: () => t('roadmap.risk_l') };
  // the content project's vocabulary (Site.roadmap.codes, carried in engine.json): code → its catalogue's text key.
  // A code no table lists is shown as written; the engine ships no project's words.
  const C = T.codes ?? {};
  const table = (name) => Object.fromEntries(Object.entries(C[name] ?? {}).map(([code, key]) => [code, () => t(key)]));
  // why the risk: risk_source codes combined with «+», shown joined with «, »
  const RISK_SOURCE = table('risk_source');
  const ROLE = table('role');
  // owner: the first the content project lists is ours (blue), the others theirs (green)
  const OWNER = Object.fromEntries(Object.entries(C.owner ?? {}).map(([code, key], i) =>
    [code, () => ({ label: t(key), cls: i === 0 ? 'owner-ours' : 'owner-theirs' })]));
  const FLAGS = { blocked: () => t('roadmap.flag_blocked'), critical: () => t('roadmap.flag_critical'), ...table('flag') };
  const byClientFlag = () => t('notation.by_client_flag');
  return {
    t, pop, twoNumbers, range,
    // the codes in table order, for a page that explains every label; a getter, so building the formatter reads no
    // key (a client script's payload carries only the keys it uses)
    get codes() {
      return { risk: Object.keys(RISK), riskSource: Object.keys(RISK_SOURCE),
               flags: C.flag_order ?? [byClientFlag(), 'blocked', 'critical'] };
    },
    risk: (code) => RISK[code]?.() ?? code,
    riskSource: (code) => code.split('+').map((k) => RISK_SOURCE[k]?.() ?? k).join(', '),
    role: (code) => ROLE[code]?.() ?? code,
    owner: (code) => OWNER[code]?.(),
    isByClient: (flags) => (flags ?? []).includes(byClientFlag()),
    flagLabel: (flag) => flag.startsWith('✂') ? t('roadmap.flag_cut', { x: flag.slice(1) })
      : flag === byClientFlag() ? t('roadmap.flag_by_client') : (FLAGS[flag]?.() ?? flag),
  };
};

// ISO date -> «01.12.2026» (full) or «01.12» (day and month, for ranges inside one season).
export const ruDate = (iso: string | null | undefined): string =>
  iso ? iso.split('-').reverse().join('.') : '—';
export const ruDayMonth = (iso: string | null | undefined): string | null =>
  iso ? iso.split('-').reverse().slice(0, 2).join('.') : null;

// The first sentence of a summary, for the rare item with no short title.
export const firstSentence = (text: string): string => {
  const i = text.search(/[.!?]\s/);
  return i === -1 ? text : text.slice(0, i + 1);
};

// The epic label: the title cut at its first «:» or «—» (bookengine/roadmap.py short_epic).
export const shortEpic = (title: string): string => title.split(':')[0].split('—')[0].trim();
