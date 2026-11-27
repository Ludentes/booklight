# Manual verification: the borscht sample book

A step-by-step check that the engine's sample book builds and that every kind of page works. Run everything from the repository root. Expect about 15 minutes.

## Build it

1. `pnpm run test`: ends with `… passed, 4 deselected`. It renders nothing.
2. `pnpm run test:sample`: `4 passed`. This is the strict build, with real diagram renders.
3. `pnpm run build:sample`: the generator's last line is `0 errors, 4 warnings`. Astro ends with `Complete!` and `All internal links are valid`.
4. `pnpm exec astro preview --port 4331`, then open `http://localhost:4331/book/`.

## Happy paths, page by page

**Home and sidebar.** The home page is «The borscht book». The sidebar has these groups, in this order:
- Overview;
- Processes («Before cooking», «At the stove», «At the table»);
- Diagrams;
- Equipment;
- Roadmap;
- Norms;
- Glossary;
- «For the team», collapsed.

**A process page: P3, Cooking the borscht.**
- The map is the default view. The tabs «sequence» and «Pot sizes» switch the pane.
- Scroll the text: the step you are reading lights up in the pane.
- Click step 1's label in the sequence view: the text scrolls to step 1.
- Step marks:
  - step 4 shows «differs in the implementation»;
  - step 5, «[later]»;
  - step 6, «[not implemented]»;
  - step 7, «[project]».
- Step 4's text links «House Recipe Book, card 3» to the card's norm page.
- Under the steps, «Pot sizes» shows the figure, its note «The small pot is for a trial batch.», and the «Portions by pot» table. Clicking the figure's «Small pot» box opens its comment.
- The page links on to P4 (step 7). Steps 2–4 list the case «The vegetables go in, in order» and the screen `p3-pot`.

**A draft: P4, Serving.**
- The sidebar label ends with «(draft)», and a banner says the texts are still being written.
- Step 3 shows no text, but the build did not fail.

**A pointer and a scheme.**
- P2 opens with the card «Scheme K before process 2», which links to Diagram K.
- On Diagram K, clicking «Pantry», «Big stove» or «Pass to the hall» jumps to its comment.
- Diagram S, «Stove setup», is under «Equipment», not «Diagrams».

**Norms.**
- The norms index groups the pages under «Kitchen Safety Code» and «House Recipe Book».
- «House Recipe Book, card 4» exists, though no shared norm defines it: it comes from P2's own spec.
- Each norm page lists the steps that cite it.

**Tests and coverage.**
- «For the team → Tests» lists three feature files.
- The broth file shows «The broth is strained» as not built yet (`@wip`).
- Coverage lists the uncovered steps and the law reference «Kitchen Safety Code, section 9» (roadmap item P-10), which has no norm page.

**Glossary and overview.**
- The glossary lists eight terms, from Beetroot to Zazharka.
- The overview's handoffs table has three rows. The P3 → P4 row shows **one** link to step 7, with «the pot goes to the hall».

**Roadmap.**
- Overview:
  - the stage Gantt shows two stages, five epics in three colours, the reserve row, two diamonds («Test batch approved», «Opening day») and the outside arrow «Inspection ≈3 weeks →»;
  - clicking a bar opens the side panel with the item;
  - the «Supply» and «Recipes» epic panels show a by-client part (6 SP and 8 SP).
- The people Gantt has three rows: Head cook, Second cook, Buyer. The head cook's bar runs over 8 March, the holiday, without a break.
- «Links and pauses» shows the dependency map: Opening waits on the fit-out and the recipes.
- «Outside milestones» shows two rows: the hygiene inspection, and the gas connection.
- An epic page, e.g. E05:
  - it lists its items with sizes in SP, risks, links to the steps (P4:1) and to the norms;
  - P-12 «Reserve» shows two people.

**Browser check.** Run `node scripts/check.mjs http://localhost:4331/book`. Everything is `true` except `h_drag_pans`, which is known (see README).

## Edge cases and negative controls

Each one is a test in `tests/sample/test_readers.py`. To see one by hand, change the source, run `pnpm run gen`, read the error, then undo with `git checkout sample/`.

| Change | Expected |
|---|---|
| In `processes.md`, turn an arrow into `Cook ->> : x` | The build stops, naming `processes.md` and the line. |
| In `d1_spec.py`, cite `ksc-99` | `p1: box «5»: unknown norm «ksc-99»` |
| In `shopping.feature`, tag `@P1:99` | `… points at P1:99; there is no such step` |
| In `prose/d1.md`, add a heading `## P1:99` | `prose/d1.md: heading P1:99 — there is no such step` |
| In `scheme-k.md`, cite card 3 under `K:big-stove` | `K:big-stove: the text cites «House Recipe Book, card 3», which the diagram does not cite at this element` |
| Delete `## K:pass` from `scheme-k.md`, then run `python3 -I build.py --strict-text` | `K:pass: no text (--strict-text)`, exit 1; without `--strict-text` it stays a warning |
| Write a file `src/content/docs/stale.md`, then build | The file is gone after the build. |

## Round trip into a content project

1. Commit the engine change, then vendor it into the content project: `dev/vendor.sh <sha> <book dir>`.
2. Run the content project's own tests.
3. Run `dev/prove.sh` for the content project before and after, then `compare_build.py` on the two (see README, *Proving an upgrade*): `0 differences`, or only the differences the change explains.
