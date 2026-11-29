# Changing pages that have comments

For the people who change the book: what happens to readers' comments when a diagram, a step or a page changes, what you do so none of them lands on the wrong box or drops out of sight, and how to close the ones your change answers.

## How threads find their place

Every step and scheme element of a built page carries two short prints of what it says (`data-lp`, `data-fp` on its section):

- the label print: the arrow (`Cook → Stove: Adds the zazharka…`) or the box's label;
- the full print: the label and the section's text together.

The step number is in neither. The build writes all prints to `dist/comment-anchors.json`. Each comment on a step or element keeps the full print of its anchor at the time it was written; comments on the page as a whole carry none. Every built page is in the map, with or without steps.

When the comments service starts with `BOOKLIGHT_COMMENTS_ANCHORS` pointing at that file, it compares the new map with the one it applied last. It then moves each thread before any reader connects:

- **Same key, same full print:** the thread stays.
- **A `comment-moves.tsv` line names the old place, and that place is gone:** the thread goes where the line says.
- **The full print is now on one other key:** the thread goes there. The same page is searched first, then the whole book. This covers a step renumbered by an insertion, a key renamed, and an element moved to another scheme.
- **Otherwise, the label print is on one other key:** the thread goes there. This covers a renumbered step whose text was also edited.
- **Nothing matches, or several places do:** the thread stays where it was. The drawer lists it under «No longer on this page» if its key is gone, and the report says why.
- **The page is gone:** the threads go to the book's front page (`index`) and show «Was on {page}». A page thread follows its page's other threads, if most went to one place.
- **A thread that went to the front page:** it still belongs to its old page. A move line from that page, or a print found elsewhere, moves it on; when the page exists again it goes back. Either way it loses «Was on». A front-page key that happens to have the same name is not its anchor.

A thread that moves keeps its comments, its resolved state and its hidden comments. The drawer heads it with the anchor's current heading, so a renumbered step shows its new number. A comment whose anchor's full print changed since it was written shows «Changed since this comment»: the reader sees that the text they commented on is not the text on the page now.

## Before you change a page

Open the page in the book and press **Comments (n)**. Read the open threads on the steps and boxes you are about to change, and decide which ones your change answers. Note the thread and what answers it; you will close it after the deploy (see *Closing what your change answers*).

## What moves by itself

You do nothing extra when you:

- insert, remove or reorder arrows, so that the steps below are renumbered;
- rename a key whose box keeps its label and text;
- move a box to another scheme with the same label and text;
- edit a step's text without touching its arrow, or edit the arrow without touching the text, but not both at once with a renumbering.

**Step numbers name a step in several places.** In this engine a step is named by its number in the diagram, in the prose headings (`## P3:4`), in the process map (`id='4'`, «steps 3–4») and in the handoffs (`P3:7	P4:1`). When you insert an arrow, renumber all of them in the same change. The build refuses a step without its text or basis, so a missed prose heading fails the build. A heading shifted onto the wrong step does not fail it: that step's text, and so its full print, changes, and its threads then move by the label print. Check the dry run (below).

## When you write a move line

Write a line in `comment-moves.tsv` at the content project's root (next to `astro.config.mjs`) when the thread's old content is no longer anywhere:

- a box is split, merged or relabelled and its text rewritten;
- a page is renamed or split, and its pages' texts change too;
- the dry run reports a thread as ambiguous or orphaned, and you know where it belongs.

One line per move, the old place, a tab, the new place:

```
# comment-moves.tsv: where a thread goes when its old place is gone. A key line beats a page line.
schemes/old-kitchen	schemes/kitchen-layout
schemes/kitchen-layout#k-pass	schemes/kitchen-layout#k-hatch
```

- `page	page` moves every thread of a page that no longer exists; each keeps its key.
- `page#key	page#key` moves the threads of one anchor.
- Both sides must have the same form. The new place must exist in this build, and each old place may appear only once. Otherwise the build stops with `comment-moves.tsv:<line>: …`.
- A line is used only while its old place is absent. If the key later exists again, its new threads stay where they are, so old lines can stay in the file.

## The dry run

After the build, before the deploy, ask what the next start would move:

```
BOOKLIGHT_COMMENTS_DB=<the server's comments.db> node comments/src/cli.ts migrate --dry-run dist/comment-anchors.json
```

The database must be the server's own, or a fresh copy of it. Run the command where the comments service runs, against its data volume (with Docker: `docker exec <container> node /app/comments/src/cli.ts migrate --dry-run /path/to/the/new/comment-anchors.json`). It prints a report and writes nothing:

- `moved`: each thread, from, to and why (`line`, `fp`, `lp`, `page-gone`, `page-follows`);
- `orphaned`: threads that stay on a key that no longer exists;
- `ambiguous`: threads whose print is on several keys, with the candidates.

Read it against your change. A thread moved by `lp` or `page-gone`, or listed as orphaned or ambiguous, is worth a look. If it belongs elsewhere, add a move line, rebuild and run the dry run again.

## The deploy

1. Put the new build in place, including `dist/comment-anchors.json`.
2. Restart the comments service. It re-anchors while it starts and logs one line: `booklight-comments: anchors <sha>: moved N, orphaned M, ambiguous K`, or `…: as last applied` when the map has not changed.
3. Readers who had the page open reconnect within seconds and see the threads in their new places.

Restart the service only after the files are in place. A restart before that applies the old map again and moves nothing; the next restart catches up.

`node comments/src/cli.ts migrations` prints the report of the last map that was applied: what the start that first saw it moved. Restarts with the same map leave it as it is. It is what the dry run printed before that start.

## Closing what your change answers

For each thread you noted before the change:

1. Open it on the deployed page. It may now be on another step number, under its current heading.
2. Reply «Fixed in book <sha>», with the commit of the book build you deployed, and one line on what changed if the diagram does not show it at once.
3. Press **Resolve**. The thread moves under «Resolved», and members and admins can press **Reopen** if the fix does not answer them; a guest who disagrees comments on the step again, which opens a new thread.

Leave threads your change does not answer open. A «Changed since this comment» note on one of them is expected: it tells the reader that the text moved on.

## Orphans

A thread under «No longer on this page» or «Was on {page}» lost its anchor. Either:

- add a move line to where it belongs, rebuild and deploy (it moves at the next start); or
- reply where its content went or why it was removed, and resolve it.

An orphan is never deleted, and `export` keeps it.
