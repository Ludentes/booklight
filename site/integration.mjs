import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const here = (p) => fileURLToPath(new URL(p, import.meta.url));
// The routes come from src/data/engine.json, which the generator writes (i18n design 27.11): one source for the
// Python links and the injected pages.
export default function bookEngine() {
  return {
    name: 'book-engine',
    hooks: {
      'astro:config:setup': ({ config, injectRoute, updateConfig }) => {
        const file = new URL('src/data/engine.json', config.root);
        if (!existsSync(file)) throw new Error('book-engine: src/data/engine.json missing — run the generator first');
        const { routes } = JSON.parse(readFileSync(file, 'utf8'));
        updateConfig({ vite: { resolve: { alias: { '@book-engine': here('./') } } } });
        injectRoute({ pattern: `/${routes.processes}/[n]`, entrypoint: here('./pages/processes/[n].astro') });
        injectRoute({ pattern: `/${routes.schemes}/[slug]`, entrypoint: here('./pages/schemes/[slug].astro') });
      },
    },
  };
}
