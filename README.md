# Booklight

The engine of a process book: a Python generator that turns a content project's model (processes, steps, norms, cases, schemes, figures) into JSON and Markdown, plus an Astro site kit that renders it inside Starlight. A content project keeps its own readers, prose, routes and Starlight config, and vendors a pinned engine commit.

Licensed under the Apache License 2.0 (`LICENSE`). The borscht book in `sample/` is a complete example.

## What is here

New here? Start with [docs/onboarding.md](docs/onboarding.md): what works, how the parts fit together, and where to make a change.


- `bookengine/`: the model (`model.py`), the config seam (`config.py`), the writers (`write/`), diagram rendering (`diagrams.py`, `svg.py`, `excerpt.py`, `mmd.py`), prose and cross-reference linking (`prose.py`, `xref.py`, `catalog.py`) and the roadmap (`roadmap.py`).
- `site/`: `integration.mjs`, nine components, `scripts/step-sync.ts` and `scripts/drag-pan.ts`, `styles/book.css`, and the two pages the integration injects.
- `sample/`: «The borscht book», an invented content project that uses every engine feature: `sample/gen/` (its readers, Site and pipeline), `sample/sources/` (processes, activity-map specs with `gen_drawio.py`, cases, figures, roadmap), `sample/prose/` (step, scheme and figure texts, the catalogue).
- `build.py`, `astro.config.mjs`, `src/`: the sample book's entry point, Starlight config, home page and hand-written roadmap pages.
- `tools/render.py`: the sample's Mermaid renderer (its `Site.render_script`).
- `auth/`: the optional sign-in service (see *Authentication*).
- `comments/`: the optional comments service, which also serves the sign-in endpoints (see *Comments*).
- `dev/`: `vendor.sh`, `compare_build.py`.
- `tests/`: the engine's unit tests (their own `Site`, `tests/unit_site.py`) and `tests/sample/`, the borscht book's tests.

## The interface

### Python: `bookengine.config`

The content project calls `configure(Site(...))` once, before any writer runs. The engine reads every path and convention from `site()`, at call time; `site()` raises `bookengine: configure(Site(...)) was not called` otherwise.

| `Site` field | What it is |
|---|---|
| `data`, `content` | where the writers put JSON (`src/data`) and Markdown pages (`src/content/docs`) |
| `public_fig`, `public_svg` | where figures and SVGs are copied for serving |
| `base` | the site's base path, prefixed to every link the writers make |
| `prose` | the content project's prose folder |
| `source_root` | the root that figure paths are shown relative to |
| `scheme_slugs`, `deploy_letters` | scheme letter → page slug; the letters listed under deployment instead of the other schemes |
| `render_script`, `activity_dir` | the Mermaid render script; the folder with the activity-map specs and `gen_drawio.py` |
| `link_rules` | extra prose links: `LinkRule(pattern, href)`, where `href(match, errors, where)` returns the page to link and may append an error |
| `texts` | the content project's catalogue (JSON): its `locale` and any subset of the keys in `bookengine/texts/en.json`; an unknown key is an error at `configure()` |
| `routes` | a `Routes` with the page slugs (`processes`, `schemes`, `norms`, `tests`, `coverage`, `overview`, `glossary`, `roadmap`, `roadmap_links`, `roadmap_milestones`); English by default; `route(name, *rest)` builds a path |
| `norm_groups` | `(pattern, label_format)` pairs grouping norm pages by act; none by default |
| `translit` | character → Latin table `slugify()` applies before dropping what is not ASCII; empty by default |
| `scheme_prose` | scheme letter → prose file name; the default is `scheme-<letter>.md` |

### Texts: `bookengine.texts`

Every text the engine shows (interface labels, messages to authors, notation such as the process prefix `P` and the anchor form `p3-18`) has a key in `bookengine/texts/en.json`, the key registry. `t(key, **kw)` formats one, `tn(key, n, **kw)` picks a plural form (`en`: one/other; `ru`: one/few/many), `catalogue()` is the merged catalogue and `missing_keys(path)` lists the keys a catalogue does not override. List values (`notation.basis_markers` and the like) are `|`-separated.

The generator writes the merged catalogue with the routes to `src/data/engine.json`. Components read it through `@book-engine/texts` (`t`, `tn`, `routes`, `engineTexts`); `@book-engine/texts-core` holds the plural rule and `fmt` without the catalogue, for client scripts. A client script gets its texts in its page's JSON payload, never by importing `engine.json`.

The writers take what the content project read: `write_process_json(book, svgs, written, handoffs_path, *, schemes, figures, pointers, panels)` and `write_glossary(book, entries, written)`. The other writers take the `Book`.

### Astro: `site/integration.mjs`

`bookEngine()` adds the Vite alias `@book-engine` → `site/` and injects `/<processes>/[n]` and `/<schemes>/[slug]`, with the slugs from `src/data/engine.json` (the generator must have run). List it in `integrations` before Starlight, and add `./engine/site/styles/book.css` to Starlight's `customCss`. Content pages import components as `@book-engine/components/<Name>.astro`.

**Data contract.** A figure's or view's `pack` field is the source file's path relative to `Site.source_root`. Engine pages and components read the content project's generated data by root-absolute path: `/src/data/processes/*.json`, `/src/data/schemes/*.json`, `/src/data/landscape.json`. The shapes are what the Python writers produce; the two halves are vendored together, so they can't drift apart.

### Roadmap: `bookengine.roadmap`, `bookengine.write.roadmap`

The second part of a book: a stage Gantt, a people Gantt, an epic-dependency map, one page per epic and the outside milestones. The content project's reader fills a `Roadmap`:
- `epics`, `items`, `milestones`, `lanes`, `people`, `outside` and `totals` as dicts with the keys in `EPIC_KEYS`, `ITEM_KEYS` and `MILESTONE_KEYS`. Items carry `law` already resolved (`{'title', 'href' or None}`), and milestones carry their cleaned texts and `duty_law`;
- `layout: RoadmapLayout`: the stages, the stage the reserve row follows, the Gantt diamonds, the merge rule (`gap_days`, `holidays`), the axis (`axis_start`, `axis_min_end`) and the reserve row's lane;
- `reserve`, the reserve item's id or `None`, and `schedule`, the raw per-person schedule rows the people Gantt draws.

Then the content project calls `check_model(rm)` (errors go to `rm.errors`), then `write_roadmap(rm, written)`. The writer writes `index.json`, `eNN.json` and `vehi.json` under `site().data / 'roadmap'`, and registers `/roadmap/`, `/roadmap/links/`, `/roadmap/eNN/` and `/roadmap/milestones/` (slugs from `Site.routes`). `law_unmatched_items(rm)` feeds the coverage page.

`Site.roadmap` (a `RoadmapStyle`) gives the lane colours and labels, the people Gantt's order, the outside step's arrow text, the flags and `codes`: the content project's vocabulary for roles, risk sources, owners and flags, as `{'role' | 'risk_source' | 'owner' | 'flag': {code: text key}}`. The engine ships no project's words. Its own labels are only the risk levels H/M/L and the flags `critical`, `blocked`, «by client» and `✂` (cut). Each key a table names is one the content project's catalogue defines (it need not be in `en.json`); a key named but never defined is an error at `configure()`. A code no table lists is shown as written. The first owner listed is «ours» (blue), the others «theirs» (green). The sample's `sample/gen/roadmap_style.py` and `sample/prose/texts.json` show the pattern. A roadmap function run without it raises `bookengine: Site.roadmap is not set`.

The components `Roadmap{Overview,Epic,Lanes,Links,People,Vehi}.astro` take the JSON through props; `RoadmapOverview` also takes `reserveId`. The engine injects no roadmap routes: the content project writes its own pages and imports the components.

## Authentication

The book is static files, so access is checked by nginx before each file is served: `auth_request` asks a small service, `auth/` (Node 24, no dependencies, SQLite through `node:sqlite`), who is reading. Everyone who gets in sees the whole book. Readers are:

- **members** and **admins**: they opened a personal invite link once and are known by name from then on;
- **guests**: they opened the shared guest link, or the deployment runs in open mode, where anyone who arrives is a guest;
- **nobody**: in closed mode they get the invite page, `<base>invite-needed/`, which shows nothing of the book.

The session is a signed cookie tied to its invite, so revoking an invite ends its sessions at the next request. If the service is down, nginx answers 500 for the book: nobody gets in, rather than everyone.

**Settings** (environment):

| Variable | |
|---|---|
| `BOOKLIGHT_AUTH_SECRET` | required, at least 32 bytes; changing it signs everyone out (invite links keep working) |
| `BOOKLIGHT_AUTH_DB` | required, the SQLite file |
| `BOOKLIGHT_AUTH_ORIGIN` | required, `scheme://host[:port]`: the links the CLI prints, and the sign-out origin check |
| `BOOKLIGHT_AUTH_BASE` | the book's base path, default `/book/` (the same as `Site.base`); one service per book |
| `BOOKLIGHT_AUTH_LISTEN` | default `127.0.0.1:4390` |
| `BOOKLIGHT_AUTH_MODE` | `closed` (default) or `open` |
| `BOOKLIGHT_AUTH_INSECURE` | `1` for a book served over plain HTTP: the cookie then has no `Secure`, which a browser would otherwise drop |

**Running it.** `docker build -f auth/Dockerfile -t booklight-auth .`, then run it with the settings, `/data` on a volume and the port published on the host's loopback only. Or run `node auth/src/main.ts` from a checkout. Put `auth/nginx-book.conf.example` in the server block that serves the book, adjusted to your base path, port and `dist/` location.

**Invites**, on the server (`docker exec <container> booklight-auth …`, or `auth/bin/booklight-auth …`):

```bash
booklight-auth invite --name "Anna"            # a personal link, role member
booklight-auth invite --name "Kim" --role admin
booklight-auth invite --guest                  # the shared guest link
booklight-auth list
booklight-auth revoke 3
```

**In the book.** The engine injects the invite page; its texts are the `auth.*` keys, so a content project's catalogue gives it its language. A project that runs the service shows who is reading next to Starlight's social icons, in the header and the mobile menu, by adding to its `starlight({...})`:

```js
components: { SocialIcons: './book/engine/site/components/AuthStatus.astro' },   // the path to the vendored engine
```

The element stays hidden unless `<base>_auth/me` answers, so a book served without the service looks as before. Tests: `pnpm run test:auth` (the nginx test runs a real nginx in Docker and is skipped without it).

## Comments

Readers who are signed in, or hold the guest link, can comment on a page: on a box or arrow of its diagram, on a step's text, or on the page as a whole. A diagram element and its text section share one key, so they share one thread. Comments appear live for everyone on the page, and everyone sees every comment.

**What readers do.** The bar beside the reader's name has **Comments (n)**, which opens the page's threads in a drawer, and **Comment mode**: while it is on, a click on a diagram element or a step heading opens that anchor's thread, instead of jumping to its text. Anchors with open threads get a count badge, both on the diagram and beside the heading. A thread whose anchor has left the page is listed under «No longer on this page». Guests type a name once; it is shown as «Name (guest)».

| Who | May |
|---|---|
| everyone | add a comment, reply, edit and hide their own comments |
| member, admin | resolve and reopen threads |
| admin | hide anyone's comment, read and restore hidden ones |

**How it works.** Each page is one Yjs document, served by Hocuspocus. Browsers connect read-only; every change is an op the reader sends, which the service checks against their session, applies, stores and only then acknowledges. Hiding removes the text from the document, so it no longer reaches anyone's browser; the service keeps it, and earlier wordings of edited comments, in its own tables. A log records who did what, without the text.

**Running it.** The comments service runs the auth endpoints too, on one port: run it instead of `auth/`, with the same settings plus `BOOKLIGHT_COMMENTS_DB`.

| Setting | Meaning |
|---|---|
| `BOOKLIGHT_COMMENTS_DB` | the comments database file (required) |
| `BOOKLIGHT_COMMENTS_ANCHORS` | the build's `dist/comment-anchors.json`: at each start, threads are re-anchored to it before the service listens (optional) |
| every `BOOKLIGHT_AUTH_*` | as in *Authentication*; `BOOKLIGHT_AUTH_ORIGIN` is also the only Origin the websocket accepts |

`docker build -f comments/Dockerfile -t booklight-comments .`, or from a checkout `pnpm --dir comments install --frozen-lockfile && pnpm --dir comments run build:client && node comments/src/main.ts`. The nginx snippet's `_comments` location carries the websocket and the client bundle. The book is built as before: the client is served by the service (`<base>_comments/client.js`), so a content project installs nothing for it, and a book that wires `AuthStatus` gets the comment controls as soon as the service runs comments.

**When the book changes.** The build prints every step and scheme section and writes `dist/comment-anchors.json`, with the hand moves from `comment-moves.tsv` at the content project's root. Put the new build in place, then restart the service: threads follow renumbered steps, renamed keys and moved pages, and a comment whose anchor changed says «Changed since this comment». `booklight-comments migrate --dry-run <map>` shows what the next start would move; `booklight-comments migrations` shows what the last one moved. The procedure for the people who change the book: [docs/comments-changing-pages.md](docs/comments-changing-pages.md).

**Export.** `booklight-comments export` prints every page's comments as one JSON file, without hidden texts, ready for a repository; `--with-hidden` puts them back, for a copy that stays on the server.

Tests: `pnpm run test:comments`. The browser test runs the built sample (`pnpm run build:sample`) behind a real nginx in Docker, with Chrome; it is skipped without them.

## Vendoring into a content project

Commit the engine change here first. Then, from the content project:

```bash
dev/vendor.sh <engine sha> <book dir>
```

`vendor.sh` replaces `book/engine/` with `git archive <sha> bookengine site`, and writes `VERSION` (the full sha) and `SHA256SUMS`. It refuses a dirty engine repo, an unknown sha, and a `book/engine/` that no longer matches its `SHA256SUMS`: an edit made there belongs in this repo. A content project can add its own test that fails on a hand edit too.

The content project puts `book/engine` on `sys.path` in its build script and on pytest's `pythonpath`, and imports `bookengine.*`.

## Proving an upgrade

An engine change that should not change the book is proved by building the content project before and after:

```bash
# build the content project with the old engine, keep its dist; vendor the new one, build again
python3 -I dev/compare_build.py <before>/dist <after>/dist
```

`compare_build.py` prints one line per difference and exits 0 only when there are none. It normalises draw.io's random export ids, Astro's scope classes (only if the renaming is one-to-one across the tree) and chunk names, and skips `pagefind/`.

## Working on the engine

```bash
pnpm install --frozen-lockfile --offline   # on the home filesystem: the offline store lives there
pnpm run test                              # unit tests and the sample's reader tests; never renders
pnpm run test:sample                       # build.py --strict-text end to end (renders: mermaid-cli, draw.io)
pnpm run build:sample                      # gen, then astro build: the whole borscht book in dist/
pnpm exec astro preview --port 4331 &  node scripts/check.mjs http://localhost:4331/book
```

`check:browser` checks P3's page (text–diagram sync, search, zoom, phone width) and the roadmap's drill-down panel. It fails one assertion, `h_drag_pans`, and failed it before the extraction too (snapshot `b0c34c8`): the map view opens fitted to the pane's width, so it cannot scroll sideways, and (h) asks for both directions.

## Starting a content project

Copy `sample/`, `build.py`, `astro.config.mjs`, `src/` and `tools/render.py`, then replace, in this order:

1. `sample/gen/paths.py`: the `Site` (paths, base, scheme letters and slugs, norm groups, link rules) and, if the book is not in English, `texts=` with a catalogue of your language and `routes=`.
2. `sample/gen/seq.py`, `maps.py`, `norms.py`, `cases.py`, `glossary.py`, `schemes.py`, `figures.py`, `roadmap.py`: the readers. Each turns one kind of source into the engine's model (`bookengine.model`, `bookengine.roadmap`); keep their return types, change what they parse.
3. `sample/sources/` and `sample/prose/`: your processes, specs, cases, figures and texts.
4. `sample/gen/roadmap_style.py` and `src/pages/roadmap/*.astro`: the roadmap's look and page texts; delete them and the roadmap writer call in `sample/gen/build.py` for a book without a roadmap.
5. `astro.config.mjs`: the title, the sidebar labels, the links validator's excludes.

Then vendor the engine (*Vendoring into a content project*) instead of keeping a copy of `bookengine/` and `site/`, and point the build script and pytest at `book/engine`.

## Conventions

- The engine ships English only (`tests/test_no_cyrillic.py`); a content project's language, notation and routes come through `Site.texts` and `Site.routes`.
- `xref.py`'s reference regex is built from the catalogue's notation.
- The English defaults carry no domain: the basis markers name «counterparty terms», the roadmap's unit is SP (story points), and prose links beyond process and scheme references come only from `Site.link_rules` (`link_refs` for prose, `apply_link_rules_html` for HTML).
- Step marks keep their codes (`target`, `demo-differs`, `not-in-demo`, `2027`, `project`) and text keys (`mark.y2027` …): content projects depend on them. Only their English values are neutral («differs in the implementation», «[not implemented]», «[later]»); a content project parses its own markers into these codes (the sample's `seq.MARKERS`).
