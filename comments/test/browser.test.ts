// The whole path in real browsers (comments plan, Task 5): the built sample behind the nginx snippet in Docker, the
// comments service in front of its auth, three readers in Chrome. Skipped without Docker, nginx:alpine, Chrome, the
// built sample (pnpm run build:sample) or the client bundle (pnpm --dir comments run build:client).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { createServer, type AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium, type BrowserContext, type Page } from 'playwright-core';
import { loadConfig } from '../../auth/src/config.ts';
import { openStore } from '../../auth/src/store.ts';
import { baseEnv } from '../../auth/test/helpers.ts';
import { createCommentsServer } from '../src/server.ts';
import { openCommentsStore } from '../src/store.ts';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const DIST = join(ROOT, 'dist'), BUNDLE = join(ROOT, 'comments/dist/client.js'), CHROME = '/usr/bin/google-chrome';
const docker = (...args: string[]) => spawnSync('docker', args, { encoding: 'utf8', timeout: 60000 });
const missing = docker('image', 'inspect', 'nginx:alpine').status !== 0 ? 'docker or nginx:alpine missing'
  : !existsSync(CHROME) ? 'no Chrome' : !existsSync(join(DIST, 'schemes/kitchen-layout/index.html')) ? 'sample not built'
  : !existsSync(BUNDLE) ? 'client bundle not built' : false;
const freePort = () => new Promise<number>((resolve) => {
  const s = createServer(); s.listen(0, '127.0.0.1', () => { const p = (s.address() as AddressInfo).port; s.close(() => resolve(p)); });
});
const PAGE = '/book/schemes/kitchen-layout/';

test('comments in the browser', { skip: missing, timeout: 120000 }, async () => {
  const example = readFileSync(join(ROOT, 'auth/nginx-book.conf.example'), 'utf8');
  const port = await freePort(), web = await freePort();
  const url = `http://127.0.0.1:${web}`;
  const dir = mkdtempSync(join(tmpdir(), 'booklight-comments-browser-'));
  const config = loadConfig(baseEnv({ BOOKLIGHT_AUTH_DB: join(dir, 'auth.db'), BOOKLIGHT_AUTH_LISTEN: `127.0.0.1:${port}`,
                                      BOOKLIGHT_AUTH_INSECURE: '1', BOOKLIGHT_AUTH_ORIGIN: url }));
  const auth = openStore(config.db), comments = openCommentsStore(join(dir, 'comments.db'));
  const serve = () => createCommentsServer(config, auth, comments, { clientJs: readFileSync(BUNDLE, 'utf8'), recheckMs: 300 });
  const server = serve();
  await server.listen();
  writeFileSync(join(dir, 'nginx.conf'), `events {}\nhttp {\n include /etc/nginx/mime.types;\n access_log off;\n` +
    ` server {\n  listen 127.0.0.1:${web};\n${example.replaceAll('127.0.0.1:4390', `127.0.0.1:${port}`)}\n }\n}\n`);
  const name = `booklight-comments-browser-${web}`;
  const run = docker('run', '-d', '--rm', '--name', name, '--network', 'host', '-v', `${join(dir, 'nginx.conf')}:/etc/nginx/nginx.conf:ro`,
                     '-v', `${DIST}:/srv/booklight/dist:ro`, 'nginx:alpine');
  assert.equal(run.status, 0, run.stderr);
  for (let i = 0; i < 100; i++) { try { await fetch(url + '/book/invite-needed/'); break; } catch { await new Promise((r) => setTimeout(r, 100)); } }
  const browser = await chromium.launch({ executablePath: CHROME, args: ['--no-sandbox'] });
  const errors: string[] = [];
  const reader = async (inv: Parameters<typeof auth.createInvite>[0]): Promise<{ ctx: BrowserContext; page: Page; id: string }> => {
    const ctx = await browser.newContext({ viewport: { width: 1400, height: 900 } });
    // counts the show-hidden requests this page sends (F7): the frames are binary, the op name is plain text in them
    await ctx.addInitScript(() => {
      (window as any).__showHidden = 0;
      const send = WebSocket.prototype.send;
      WebSocket.prototype.send = function (d: any) {
        try { if (new TextDecoder('latin1').decode(d).includes('show-hidden')) (window as any).__showHidden++; } catch { /* not bytes */ }
        return send.call(this, d);
      };
    });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => errors.push(String(e)));
    const { token, invite } = auth.createInvite(inv);
    await page.goto(`${url}/book/_auth/redeem?t=${token}&next=${encodeURIComponent(PAGE)}`);
    await page.locator('.bl-comments-count').first().waitFor({ state: 'visible', timeout: 15000 });
    await page.waitForFunction(() => !document.querySelector('.bl-comments-offline:not([hidden])'), null, { timeout: 15000 });
    return { ctx, page, id: invite.id };
  };
  const drawer = (p: Page) => p.locator('aside.bl-drawer');
  const box = (p: Page) => p.locator('.diagram-pane g[data-step="k-pass"]:not(.bl-badge)').first();
  const headingBadge = (p: Page) => p.locator('section#k-pass .bl-badge');
  const openList = async (p: Page) => {
    if (!(await drawer(p).isVisible()) || (await drawer(p).getAttribute('data-view')) !== 'list') await p.locator('.bl-comments-count').first().click();
    await p.locator('aside.bl-drawer[data-view="list"]').waitFor();
  };
  try {
    const anna = await reader({ kind: 'personal', name: 'Anna' });
    const kim = await reader({ kind: 'guest' });
    const boss = await reader({ kind: 'personal', name: 'Boss', role: 'admin' });

    // comment mode on a scheme box opens its thread; adding a comment shows its badge on the box and the heading, everywhere
    await anna.page.locator('.bl-comments-mode').first().click();
    await box(anna.page).click();
    await drawer(anna.page).waitFor({ state: 'visible' });
    assert.match(await drawer(anna.page).locator('.bl-thread h3').first().innerText(), /pass/i);
    await drawer(anna.page).locator('textarea').first().fill('Check the pass width');
    await drawer(anna.page).getByRole('button', { name: 'Add a comment' }).click();
    for (const p of [anna.page, kim.page]) {
      await headingBadge(p).waitFor({ timeout: 10000 });
      assert.equal(await headingBadge(p).innerText(), '1');
      await p.locator('.diagram-pane g.bl-badge').first().waitFor({ state: 'attached' });
    }
    assert.equal(await kim.page.locator('.bl-comments-count').first().innerText(), 'Comments (1)');

    // a guest replies under the name they type once
    await headingBadge(kim.page).click();
    await drawer(kim.page).locator('input').fill('Kim');
    await drawer(kim.page).locator('textarea').first().fill('Agreed');
    await drawer(kim.page).getByRole('button', { name: 'Reply' }).click();
    await anna.page.locator('aside.bl-drawer .bl-comment', { hasText: 'Agreed' }).waitFor();
    assert.match(await anna.page.locator('aside.bl-drawer .bl-comment', { hasText: 'Agreed' }).innerText(), /Kim \(guest\)/);

    // a member resolves: the thread moves under Resolved for both, the badges go
    await drawer(anna.page).getByRole('button', { name: 'Resolve' }).click();
    await headingBadge(kim.page).waitFor({ state: 'detached' });
    await openList(kim.page);
    await kim.page.locator('aside.bl-drawer details.bl-resolved', { hasText: 'Check the pass width' }).waitFor({ state: 'attached' });

    // test_comment_text_is_never_html
    const evil = '<img src=x onerror="window.__x=1">';
    await drawer(kim.page).locator('.bl-thread').first().locator('textarea').fill(evil);
    await drawer(kim.page).getByRole('button', { name: 'Add a comment' }).first().click();
    for (const p of [kim.page, anna.page]) {
      await openList(p);
      await p.locator('aside.bl-drawer .bl-comment-text', { hasText: evil }).waitFor();
      assert.equal(await p.evaluate(() => (window as any).__x), undefined);
      assert.equal(await p.locator('aside.bl-drawer img').count(), 0);
    }

    // an admin hides the guest's comment: it is gone from the guest's page, shown as hidden
    await openList(boss.page);
    const li = boss.page.locator('aside.bl-drawer .bl-comment', { hasText: evil });
    await li.getByRole('button', { name: 'Hide' }).click();
    await kim.page.locator('aside.bl-drawer .bl-comment-hidden', { hasText: 'Hidden by Boss' }).waitFor();
    assert.equal(await kim.page.evaluate((t) => document.body.innerText.includes(t), evil), false);
    await boss.page.locator('aside.bl-drawer .bl-was-hidden', { hasText: evil }).waitFor();   // the admin still reads it

    // F7: an admin opening a page with three hidden comments asks for each hidden text once
    for (const t of ['second one', 'third one']) {
      await openList(kim.page);
      await drawer(kim.page).locator('.bl-thread').first().locator('textarea').fill(t);
      await drawer(kim.page).locator('.bl-thread').first().locator('form button[type=submit]').click();
      await openList(boss.page);
      await boss.page.locator('aside.bl-drawer .bl-comment', { hasText: t }).getByRole('button', { name: 'Hide' }).click();
      await boss.page.locator('aside.bl-drawer .bl-was-hidden', { hasText: t }).waitFor();
    }
    await boss.page.reload();
    await boss.page.waitForFunction(() => !document.querySelector('.bl-comments-offline:not([hidden])'));
    await openList(boss.page);
    await boss.page.locator('aside.bl-drawer .bl-was-hidden').nth(2).waitFor();
    await boss.page.waitForTimeout(500);
    assert.equal(await boss.page.evaluate(() => (window as any).__showHidden), 3);

    // updates plan, Task 5: a comment remembers what its box said; a reader whose page says something else is told
    await drawer(anna.page).getByRole('button', { name: 'Close' }).click();
    await box(anna.page).click();
    await drawer(anna.page).locator('.bl-thread').first().locator('textarea').fill('Is the pass wide enough now?');
    await drawer(anna.page).getByRole('button', { name: 'Add a comment' }).click();
    await headingBadge(kim.page).waitFor({ timeout: 10000 });
    await kim.page.evaluate(() => document.querySelector('section#k-pass')!.setAttribute('data-fp', '000000000000'));
    await headingBadge(kim.page).click();
    await kim.page.locator('aside.bl-drawer .bl-comment', { hasText: 'Is the pass wide enough now?' }).locator('.bl-changed', { hasText: 'Changed since this comment' }).waitFor();
    await anna.page.locator('aside.bl-drawer .bl-comment', { hasText: 'Is the pass wide enough now?' }).waitFor();
    assert.equal(await anna.page.locator('aside.bl-drawer .bl-changed').count(), 0);
    // a thread is headed by its anchor's heading as this build prints it (a renumbered step shows its new number), badge aside
    await kim.page.evaluate(() => { const h = document.querySelector('section#k-pass :is(h2,h3,h4)')!; for (const n of [...h.childNodes]) if (!(n instanceof Element && n.classList.contains('bl-badge'))) n.remove(); h.prepend('K:pass Pass to the hall, widened'); });
    await drawer(kim.page).getByRole('button', { name: 'Close' }).click();
    await headingBadge(kim.page).click();
    assert.equal(await drawer(kim.page).locator('.bl-thread h3').first().innerText(), 'K:pass Pass to the hall, widened');

    // comment mode off: a click on the box is the usual jump to its text, no drawer
    await anna.page.locator('.bl-comments-mode').first().click();
    await drawer(anna.page).getByRole('button', { name: 'Close' }).click();
    await box(anna.page).click();
    await anna.page.waitForTimeout(300);
    assert.equal(await drawer(anna.page).isVisible(), false);

    // F5: a guest whose link is revoked is dropped, and the bar says offline and stays so (it does not come back
    // «online» when the socket reconnects and the session is refused)
    await kim.page.evaluate(() => {
      const note = document.querySelector('.bl-comments-offline')!;
      const seen: string[] = ((window as any).__online = []);
      new MutationObserver(() => seen.push(note.hasAttribute('hidden') ? 'online' : 'offline'))
        .observe(note, { attributes: true, attributeFilter: ['hidden'] });
    });
    auth.revoke(kim.id);
    docker('restart', '-t', '0', name);   // the network drops (nginx goes away mid-socket); the guest comes back refused
    await kim.page.waitForTimeout(8000);   // past the provider's reconnect delay
    const seen: string[] = await kim.page.evaluate(() => (window as any).__online);
    assert.equal(seen[0], 'offline', JSON.stringify({ seen, errors }));
    assert.equal(seen.includes('online'), false, JSON.stringify(seen));

    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
    docker('rm', '-f', name);
    await server.destroy(); auth.close(); comments.close();
  }
});
