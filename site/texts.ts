// The engine's texts on the Astro side (i18n design 27.11): src/data/engine.json, which the generator writes from
// bookengine/texts/en.json and the content project's catalogue. Same plural rule and placeholders as bookengine/texts.py
// (tests/test_texts_ts.py proves they agree).
import data from '/src/data/engine.json';

export const locale: string = data.locale;
export const routes: Record<string, string> = data.routes;

import { fmt, pluralForm } from './texts-core';

export { fmt, pluralForm };
// the whole catalogue, for helpers that take their texts as an argument (roadmap-format's formatter)
export const engineTexts = { locale: data.locale as string, texts: data.texts as Record<string, unknown>,
                             codes: (data as { codes?: Record<string, unknown> }).codes ?? {} };

const value = (key: string) => {
  const v = (data.texts as Record<string, unknown>)[key];
  if (v === undefined) throw new Error(`book-engine: no text key ${key}`);
  return v;
};

export const t = (key: string, vars: Record<string, unknown> = {}): string => fmt(value(key) as string, vars);

export const tn = (key: string, n: number, vars: Record<string, unknown> = {}): string => {
  const forms = value(key) as Record<string, string>;
  const form = pluralForm(locale, n);
  if (!(form in forms)) throw new Error(`book-engine: text ${key}: no plural form ${form}`);
  return fmt(forms[form], { ...vars, n });
};
