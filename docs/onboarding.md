# Onboarding: working on Booklight

For a developer who is new to this repository: what Booklight does today, how the parts fit together, and where to make a change. The README is the reference for every setting and interface; this page is the map that tells you which part of the README you need. Plan an hour to read it and build the sample.

## What Booklight is

A process book is a website that explains how an organisation works, one process at a time. Each process page shows a diagram beside its text: the steps of a sequence diagram or an activity map, each with its own prose, the norms (rules, codes, contracts) it rests on, and the test cases that cover it. Scrolling the text lights up the step on the diagram; clicking a step on the diagram jumps to its text.

Booklight is the engine of such a book, in two halves that always ship together:

- **The generator** (Python, `bookengine/`) reads a content project's model of its processes, checks it and writes JSON and Markdown.
- **The site kit** (Astro and Starlight, `site/`) turns that output into pages: components, two injected routes, client scripts and a stylesheet.

A **content project** is the book itself: its sources, its prose, its readers (the code that parses its sources), its routes and its Starlight config. It does not copy the engine by hand; it vendors a pinned engine commit. `sample/` holds «The borscht book», an invented content project that uses every feature, and it is the best place to learn from.

Two optional services sit beside a deployed book: `auth/` lets only invited readers in, and `comments/` adds live comment threads on diagrams and steps.

## What works today

| Area | What a reader or author gets | Where |
|---|---|---|
| Process pages | sequence diagram and activity map side by side with the text, text–diagram sync, zoom, drag to pan, tabs for extra views and figures | `site/components/ProcessPage.astro`, `DiagramPane.astro`, `site/scripts/step-sync.ts` |
| Scheme pages | architecture and equipment schemes with a text section per element | `SchemeSection.astro`, `bookengine/write/scheme_json.py` |
| Figures and tables | Mermaid figures with comments per box, tables under a process | `Figures.astro`, `bookengine/write/figure_sections.py` |
| Norms | one page per norm, grouped by act, linked from every step that cites it | `bookengine/write/norm_pages.py`, `NormRef.astro` |
| Cases and coverage | which test cases cover which steps, and which steps have none | `bookengine/write/coverage.py` |
| Overview, process map, glossary | the book's front pages, the handoffs between processes | `overview.py`, `landscape.py`, `glossary.py`, `ProcessMap.astro` |
| Step marks | «differs in the implementation», «[later]», «[not implemented]», «[project]» on a step | `bookengine/model.py`, the content project's markers |
| Drafts | a process listed as a draft builds with missing texts and shows a banner | `drafts.txt` in the content project |
| Roadmap | stage and people Gantt charts, epic dependency map, epic pages, outside milestones | `bookengine/roadmap.py`, `bookengine/write/roadmap.py`, `Roadmap*.astro` |
| Any language | every interface text, the notation and the routes come from the content project's catalogue | `bookengine/texts/en.json`, `Site.texts`, `Site.routes` |
| Sign-in | invite links, roles (admin, member, guest), open or closed mode, behind nginx `auth_request` | `auth/` |
| Comments | live threads on diagram elements, steps and whole pages; resolve, hide, re-anchoring when pages change | `comments/` |
| Search | Starlight's Pagefind search over the whole book | Starlight |

Known gaps: the browser check fails one assertion, `h_drag_pans` (the map view opens fitted to the pane's width, so it cannot scroll sideways); in the comments drawer, clicking a thread does not scroll the page to its anchor; there is no book-wide list of comments.

## Your first hour

You need Node 24, pnpm, Python 3.12 or later with `uv`, and for the full build `mermaid-cli` and draw.io (the diagram renderers the sample's `tools/render.py` and `gen_drawio.py` call). Docker and Chrome are needed only for the nginx and browser tests, which skip themselves without them.

```bash
pnpm install --frozen-lockfile
pnpm run test                      # the engine's unit tests and the sample's reader tests; renders nothing
pnpm run build:sample              # generator, then astro build: the whole borscht book in dist/
pnpm exec astro preview --port 4331
```

Open `http://localhost:4331/book/`, then follow [borscht-verification.md](borscht-verification.md), which walks every kind of page in about 15 minutes. After that, open `sample/sources/processes.md` and `sample/prose/d3.md` next to the P3 page in the browser: most of what follows is visible in those three.

To try sign-in and comments by hand, run `dev/comments-try.sh` after the build: it serves the sample behind nginx in Docker with the comments service, and prints three invite links (member, admin, guest). Open two of them in different browsers and comment on P3.

## How a book is built

```
content project sources ──readers──▶ model (Book) ──check──▶ writers ──▶ src/data/*.json, src/content/docs/*.md
                                                                                     │
                                                         astro build ◀── site kit ◀──┘
                                                              │
                                                              ▼
                                                 dist/  (+ dist/comment-anchors.json)
```

**Configure.** The content project's build script calls `configure(Site(...))` once (`bookengine/config.py`). `Site` holds every path and convention the engine needs: where to write, the base path, scheme letters and slugs, link rules, the text catalogue, the routes. Nothing in the engine knows a project's paths otherwise; it calls `site()` at the moment it needs one. In the sample this is `sample/gen/paths.py`.

**Read.** Readers are the content project's code, not the engine's. Each turns one kind of source into the engine's model (`bookengine/model.py`: `Process`, `Step`, `Norm`, `Case`, `Scheme`, `Figure`, `Book`). The sample's readers in `sample/gen/` show one way to write sources:

- `seq.py` reads the Mermaid sequence diagrams in `sample/sources/processes.md`; each arrow is a step;
- `maps.py` loads the activity-map specs (`sample/sources/activity/d*_spec.py`), which `gen_drawio.py` turns into draw.io maps;
- `norms.py` reads the norms library, `cases.py` the Gherkin `.feature` files (tags such as `@P3:2–4` name the steps a case covers), `schemes.py` and `figures.py` the schemes and figures, `glossary.py` the glossary, `roadmap.py` the roadmap JSON.

Another project may keep its sources in YAML, a spreadsheet or a database: only the readers change.

**Join and check.** `bookengine.model.join()` puts the processes, maps, norms and cases into one `Book`; `check()` and the prose checks in `bookengine/prose.py` append every problem they find to `book.errors` (a step with no text, a norm key nobody defined, a prose heading for a step that does not exist). The pipeline in `sample/gen/build.py` reads and checks everything first and writes nothing if any check failed, so a broken source never leaves a half-written book behind.

**Write.** The writers in `bookengine/write/` produce one JSON file per process and scheme, the Markdown pages for norms, cases, coverage, overview and glossary, the sidebars, and `src/data/engine.json` (the merged text catalogue and the routes). `bookengine/diagrams.py` renders the diagrams to SVG through the content project's render script. `check_links()` then refuses a link to a page that was not written.

**Render.** `astro build` runs the site kit. `site/integration.mjs` reads the routes from `engine.json`, injects `/<processes>/[n]` and `/<schemes>/[slug]`, aliases `@book-engine` to `site/`, and after the build writes `dist/comment-anchors.json`, the map of every step and scheme element the comments service anchors threads to. Content pages that are not generated (the home page, the roadmap pages) live in the content project's `src/` and import the components.

**The data contract.** The JSON the writers produce is exactly what the components read; there is no schema file between them. The two halves are vendored together from one commit, so they cannot drift. If you change what a writer emits, change the component that reads it in the same commit.

## Prose, references and texts

Step texts live in one Markdown file per process (`sample/prose/d3.md`), with a heading per step (`## P3:4`). A step's number is its arrow's number in the diagram, and the same number appears in the prose heading, the activity map's step `id`, the cases' tags and the handoffs (`sample/prose/handoffs.tsv`). The build refuses a step with no text unless the process is a draft.

`bookengine/xref.py` turns references in prose into links: `P3:4` to a step, a scheme letter and key to a scheme element. The reference forms are built from the catalogue's notation, so a book in another language writes its own. Any other link (a norm named in prose, for instance) comes from `Site.link_rules`: a regex and a function that returns the page.

Every text the engine shows has a key in `bookengine/texts/en.json`. A content project overrides any subset in its own catalogue (`sample/prose/texts.json`, `Site.texts`), including its `locale`, which selects the plural rules (`tn()`), and adds its own keys (the roadmap's vocabulary, for instance). Components read texts through `@book-engine/texts`; client scripts get theirs in the page's JSON payload. The engine itself ships English only, and a test fails on any Cyrillic in it.

## Sign-in and comments

Both are optional, and a book built without them looks as before.

**Sign-in** (`auth/`, Node 24, no dependencies, SQLite through `node:sqlite`): nginx asks the service on every request (`auth_request`) who is reading. Invites are links printed by `booklight-auth invite`; opening one sets a signed cookie tied to that invite, so revoking the invite ends its sessions. Closed mode shows the invite page to anyone without a session; open mode lets everyone in as a guest. If the service is down, nginx answers 500: nobody gets in, rather than everyone. The reader's name appears in the header once the project wires `AuthStatus.astro` (README, *Authentication*).

**Comments** (`comments/`): the same service, plus one Yjs document per page served over a websocket by Hocuspocus. Browsers connect read-only; each change is an operation the server checks against the reader's role (`comments/src/model.ts`), applies, stores and only then acknowledges. The client (`comments/client/`) is a small bundle the service serves itself, so a content project installs nothing. Threads are keyed by anchor: a step and its diagram element share one key, and the page as a whole has its own. When the book changes, the service compares the new `comment-anchors.json` with the last one it applied and moves threads to renumbered steps, renamed keys and moved pages (`comments/src/migrate.ts`); what it cannot place stays visible as «No longer on this page». The editors' side of that is in [comments-changing-pages.md](comments-changing-pages.md).

## Where to make a change

**Start your own book.** Copy `sample/`, `build.py`, `astro.config.mjs`, `src/` and `tools/render.py`, then follow the README's *Starting a content project*: the `Site` first, then the readers, then your sources and prose, then the Starlight config. Vendor the engine (`dev/vendor.sh <sha> <book dir>`) instead of keeping a copy: `vendor.sh` refuses a vendored tree someone edited by hand, because an engine fix belongs here, where every book gets it.

**Read a new kind of source.** Write a reader in your content project that returns the engine's model types, and call it from your pipeline. Keep the reader's return type and test it on its own, the way `tests/sample/` tests the sample's readers. The engine does not change.

**Show something new on a step or page.** Add the field to the model (`bookengine/model.py`), fill it in the reader, emit it in the writer (usually `bookengine/write/process_json.py`), and read it in the component (usually `StepSection.astro` or `ProcessPage.astro`), all in one commit. Add a writer test in `tests/` that asserts the JSON, and extend the sample so the borscht book shows it; `pnpm run test:sample` then proves it renders.

**Add a component.** Put it in `site/components/`; content pages import it as `@book-engine/components/<Name>.astro`. Style it in `site/styles/book.css` with the engine's own classes only (`tests/test_no_project_css.py` keeps a project's page kinds out). Every visible string goes through a text key.

**Add an interface text.** Add the key with its English value to `bookengine/texts/en.json`, use it through `t()` or `tn()` in Python or `@book-engine/texts` in a component, and give the sample's catalogue a value if the sample overrides that group. A key a catalogue overrides but the registry lacks is an error at `configure()`, so typos surface at once.

**Add a route.** Add the slug to `Routes` in `bookengine/config.py` with an English default, build links with `route(name, ...)`, and if the page is injected, read the slug from `engine.json` in `site/integration.mjs`. `tests/test_routes.py` shows the pattern.

**Add a step mark or a prose link.** Marks keep fixed codes (`target`, `demo-differs`, `not-in-demo`, `2027`, `project`) and text keys; a content project maps its own markers onto them (the sample's `seq.MARKERS`). A new kind of prose link is a `LinkRule` in your `Site`, not engine code.

**Change the roadmap's vocabulary.** Roles, risk sources, owners and flags are codes the content project defines in `Site.roadmap.codes` with keys in its own catalogue (`sample/gen/roadmap_style.py`). The engine ships no project's words.

**Change the sign-in or comments service.** Both are TypeScript run directly by Node 24, tested with `node --test`. Permissions live in one place each: `auth/src/identify.ts` for who a request is, `comments/src/model.ts` for what each role may do to a thread. `identify()` is also the seam for single sign-on: an adapter that returns an `Identity` from your own login replaces it, and the endpoints and the comments service see no difference. A new setting is an environment variable read in `auth/src/config.ts` (both services load it) or, for a comments-only one, in `comments/src/main.ts`, and documented in the README's table. The nginx snippet (`auth/nginx-book.conf.example`) is part of the interface: change it together with the code and with the nginx test.

**Change how threads follow page changes.** The anchor map is written by `site/comment-anchors.mjs`; the matching rules are in `comments/src/migrate.ts` and described for editors in [comments-changing-pages.md](comments-changing-pages.md). Change all three together.

## Tests: which to run for what

| You changed | Run |
|---|---|
| anything in `bookengine/` or the sample's readers | `pnpm run test` |
| a writer, a component or the sample's sources | `pnpm run test:sample`, then `pnpm run build:sample` and a look in the browser |
| client scripts (sync, zoom, pan) | `pnpm run build:sample`, `astro preview`, then `node scripts/check.mjs http://localhost:4331/book` |
| `auth/` | `pnpm run test:auth` |
| `comments/`, `site/comment-anchors.mjs` | `pnpm run test:comments` (the browser test needs `pnpm run build:sample` first, Docker and Chrome) |
| an engine change that should not change any book | build a content project with the old engine and the new one, then `python3 -I dev/compare_build.py <before>/dist <after>/dist`: it exits 0 only when the two trees match |

Write the failing test first. A bug report becomes a regression test in the same commit as its fix.

## Rules the codebase keeps

- **The engine knows no project.** Paths, words, notation, routes, colours and vocabularies come through `Site`. If a change needs a project's word in `bookengine/` or `site/`, it belongs in the content project's catalogue or config instead.
- **English in the engine, any language in a book.** `tests/test_no_cyrillic.py` guards the first; the catalogue and routes give the second.
- **Check everything, then write.** A failing source stops the build before anything is cleared or written.
- **Generated files are never edited.** `src/data/`, `src/content/docs/` (except the home page) and `dist/` are rewritten on every build; change the source or the writer.
- **The vendored engine is never edited in a content project.** Fix it here, commit, vendor the new sha.
- **Fail closed.** With the sign-in service down, the book answers 500 rather than opening to everyone.
