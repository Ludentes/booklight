// The catalogue's pure helpers (i18n design 27.11): the plural rule and {name} placeholders, the same as
// bookengine/texts.py (tests/test_texts_ts.py proves they agree). No catalogue here, so a client script may import it
// without bundling src/data/engine.json.

export const pluralForm = (loc, n) => {
  n = Math.abs(n);   // the sign never changes the form, as in texts.py
  if (loc === 'en') return n === 1 ? 'one' : 'other';
  if (loc === 'ru') {
    const a = n % 100, b = n % 10;
    if (b === 1 && a !== 11) return 'one';
    if (b >= 2 && b <= 4 && !(a >= 12 && a <= 14)) return 'few';
    return 'many';
  }
  return 'other';
};

export const fmt = (s, vars = {}) => {
  // {{ and }} are literal braces, as in Python's str.format
  return s.replace(/\{\{|\}\}|\{(\w+)\}/g, (m, k) => {
    if (m === '{{') return '{';
    if (m === '}}') return '}';
    if (!(k in vars)) throw new Error(`book-engine: no value for {${k}} in «${s}»`);
    return String(vars[k]);
  });
};
