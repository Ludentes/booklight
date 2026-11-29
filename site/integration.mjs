import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { anchorMap } from './comment-anchors.mjs';
import { fileURLToPath } from 'node:url';
const here = (p) => fileURLToPath(new URL(p, import.meta.url));
// The routes come from src/data/engine.json, which the generator writes (i18n design 27.11): one source for the
// Python links and the injected pages.
export default function bookEngine() {
  let root;
  return {
    name: 'book-engine',
    hooks: {
      'astro:config:setup': ({ config, injectRoute, updateConfig }) => {
        root = config.root;
        const file = new URL('src/data/engine.json', config.root);
        if (!existsSync(file)) throw new Error('book-engine: src/data/engine.json missing — run the generator first');
        const { routes } = JSON.parse(readFileSync(file, 'utf8'));
        updateConfig({ vite: { resolve: { alias: { '@book-engine': here('./') } } } });
        injectRoute({ pattern: `/${routes.processes}/[n]`, entrypoint: here('./pages/processes/[n].astro') });
        injectRoute({ pattern: `/${routes.schemes}/[slug]`, entrypoint: here('./pages/schemes/[slug].astro') });
        // the page nginx shows a reader without a session (auth design): a fixed path the nginx snippet names
        injectRoute({ pattern: '/invite-needed/index.html', entrypoint: here('./pages/invite-needed.ts') });
      },
      // the anchor map the comments service re-anchors threads from (comments design, *When the book changes*)
      'astro:build:done': ({ dir }) => {
        const moves = new URL('comment-moves.tsv', root);
        const map = anchorMap(fileURLToPath(dir), existsSync(moves) ? readFileSync(moves, 'utf8') : null);
        writeFileSync(new URL('comment-anchors.json', dir), JSON.stringify(map) + '\n');
      },
    },
  };
}
