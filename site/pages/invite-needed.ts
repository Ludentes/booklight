// The page a reader without a session sees (auth design, *In the book's pages*). An endpoint, not a page: Astro writes
// its body verbatim, so there is no Starlight layout (no sidebar, search or page titles) and no /_astro/ script —
// nginx serves it without a session.
import { locale, t } from '../texts.ts';

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);

export function GET(): Response {
  const title = esc(t('auth.invite_title'));
  const html = `<!doctype html>
<html lang="${esc(locale)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>${title}</title>
<style>
  body { font: 1.1rem/1.6 system-ui, sans-serif; margin: 0; min-height: 100vh; display: grid; place-items: center;
         background: #f6f6f4; color: #1b1b1b; }
  main { max-width: 32rem; padding: 2rem 1rem; }
  h1 { font-size: 1.6rem; margin: 0 0 .75rem; }
  @media (prefers-color-scheme: dark) { body { background: #17181c; color: #e8e8e8; } }
</style>
</head>
<body>
<main>
<h1>${title}</h1>
<p>${esc(t('auth.invite_body'))}</p>
</main>
</body>
</html>
`;
  return new Response(html, { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
}
