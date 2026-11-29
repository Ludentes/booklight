// @ts-check
// The engine's sample book, «The borscht book» (pnpm run build:sample). A content project keeps its own config and
// lists bookEngine() the same way; see README. The generator (build.py) writes the sidebars read here.
import fs from 'node:fs';
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import starlightLinksValidator from 'starlight-links-validator';
import bookEngine from './site/integration.mjs';

const read = (name) => {
  const f = new URL(`./src/data/${name}`, import.meta.url);
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf-8')) : [];
};
const processes = read('sidebar.json');
const schemes = read('schemes-sidebar.json');
const deploy = read('deploy-sidebar.json');

export default defineConfig({
  base: '/book',   // sample/gen/paths.py sample_site().base
  integrations: [
    bookEngine(),
    starlight({
      title: 'The borscht book',
      defaultLocale: 'root',
      locales: { root: { label: 'English', lang: 'en' } },
      plugins: [starlightLinksValidator({ exclude: ['/processes/**', '/book/processes/**', '/schemes/**',
        '/book/schemes/**', '/roadmap/**', '/book/roadmap/**'] })],
      customCss: ['./site/styles/book.css'],
      // the sample runs with the auth service in mind: the sign-in status beside the social icons (README, *Authentication*)
      components: { SocialIcons: './site/components/AuthStatus.astro' },
      sidebar: [
        { label: 'Overview', link: '/overview/' },
        { label: 'Processes', items: processes },
        ...(schemes.length ? [{ label: 'Diagrams', items: schemes }] : []),
        ...(deploy.length ? [{ label: 'Equipment', items: deploy }] : []),
        { label: 'Roadmap', items: [
          { label: 'Overview', link: '/roadmap/' },
          { label: 'Links and pauses', link: '/roadmap/links/' },
          { label: 'Outside milestones', link: '/roadmap/milestones/' },
        ] },
        { label: 'Norms', link: '/norms/' },
        { label: 'Glossary', link: '/glossary/' },
        { label: 'For the team', collapsed: true, items: [
          { label: 'Tests', link: '/tests/' },
          { label: 'Coverage', link: '/coverage/' },
        ] },
      ],
    }),
  ],
});
