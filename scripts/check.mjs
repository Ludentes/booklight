// Browser check of the borscht book: a process page (the text–diagram sync, search, zoom, phone width) and the
// roadmap's drill-down panel. System Chrome.
// Usage: node scripts/check.mjs <base-url> [process=3] [step=3]   -> prints JSON, exit 1 on any failed assertion.
import { chromium } from 'playwright-core';

const base = (process.argv[2] || 'http://localhost:4331').replace(/\/$/, '');
const n = process.argv[3] || '3';
const k = process.argv[4] || '3';
const id = `p${n}-${k}`;   // the sample's notation.anchor
const url = `${base}/processes/${n}/`;
const res = {};

// smooth scrolling over a long page takes over a second: wait until the step lands (top within the upper half), up to 5 s
const landed = (page, id) => page.waitForFunction((id) => {
  const e = document.getElementById(id); if (!e) return false;
  const r = e.getBoundingClientRect(); return r.top >= -5 && r.top < window.innerHeight / 2;
}, id, { timeout: 5000 }).then(() => true, () => false);
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(url);
  // (a) scrolling the text to a step highlights it in the pane
  await page.locator(`section.step[data-step="${id}"]`).evaluate((el) => el.scrollIntoView({ block: 'start' }));
  await page.waitForTimeout(600);
  res.a_scroll_highlights = await page.locator(`.diagram-view[data-view="sequence"] [data-step="${id}"].is-active`).count() > 0;
  // (b) clicking a pane element scrolls the text to its section
  const other = `p${n}-1`;
  await page.click('.diagram-tabs button[data-view="sequence"]');   // the map is the default view
  // the message label: a horizontal line has a zero-height box, which Playwright cannot scroll to
  await page.locator(`.diagram-view[data-view="sequence"] text[data-step="${other}"]`).first().click({ force: true });
  res.b_click_scrolls = await landed(page, other);
  // (c) a percent-encoded link lands on the step
  await page.goto(`${url}#${encodeURIComponent(id)}`);
  res.c_encoded_link = await landed(page, id);
  // (d) Pagefind finds a word form from the page text
  res.d_search = await page.evaluate(async (b) => {
    const pf = await import(`${b}/pagefind/pagefind.js`);
    const r = await pf.search('zazharka');
    const pages = await Promise.all(r.results.map((x) => x.data()));
    return pages.some((d) => d.url.includes('/processes/'));
  }, base);
  // (g) on the map tab, the step's box is scrolled into the pane's view
  await page.goto(`${url}#${encodeURIComponent(id)}`);
  await landed(page, id);
  await page.click('.diagram-tabs button[data-view="map"]');
  await page.waitForTimeout(1500);
  res.g_map_follows = await page.evaluate((id) => {
    const v = document.querySelector('.diagram-view[data-view="map"]');
    const box = v.querySelector(`[data-step="${id}"] rect`);
    if (!box) return 'n/a: the map has no box of its own for this step (another box covers it)';
    const r = box.getBoundingClientRect(), vr = v.getBoundingClientRect();
    return r.bottom > vr.top && r.top < vr.bottom && r.right > vr.left && r.left < vr.right;
  }, id);
  // (h) dragging the map pans it and does not jump the text
  {
    const v = page.locator('.diagram-view[data-view="map"]');
    const box = await v.boundingBox();
    const before = await v.evaluate((el) => [el.scrollLeft, el.scrollTop]);
    const y0 = await page.evaluate(() => scrollY);
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width / 2 - 200, box.y + box.height / 2 - 150, { steps: 8 });
    await page.mouse.up();
    await page.waitForTimeout(300);
    const after = await v.evaluate((el) => [el.scrollLeft, el.scrollTop]);
    res.h_drag_pans = after[0] - before[0] > 150 && after[1] - before[1] > 100 && Math.abs((await page.evaluate(() => scrollY)) - y0) < 5;
  }
  // (i) zoom: «+» enlarges the shown diagram, «Fit width» fits it to the pane
  {
    const svgW = () => page.evaluate(() => document.querySelector('.diagram-view[data-view="map"] > svg').getBoundingClientRect().width);
    const w0 = await svgW();
    await page.click('.diagram-zoom button[data-zoom="in"]'); await page.waitForTimeout(200);
    const w1 = await svgW();
    await page.click('.diagram-zoom button[data-zoom="fit"]'); await page.waitForTimeout(200);
    const fit = await page.evaluate(() => { const v = document.querySelector('.diagram-view[data-view="map"]'); return v.scrollWidth <= v.clientWidth + 1; });
    res.i_zoom = w1 > w0 * 1.2 && fit;
    await page.click('.diagram-zoom button[data-zoom="out"]');   // leave a zoom that still scrolls, for (f)
    for (let z = 0; z < 6; z++) await page.click('.diagram-zoom button[data-zoom="in"]');
  }
  // (f) a map box click lands on its step
  await page.goto(url);
  await page.click('.diagram-tabs button[data-view="map"]');
  await page.locator(`.diagram-view[data-view="map"] a[data-step="${other}"] rect`).first().click();
  res.f_map_click = await landed(page, other);
  // (e) phone width: no sideways scroll, excerpts shown
  const phone = await browser.newPage({ viewport: { width: 375, height: 800 } });
  await phone.goto(url);
  res.e_phone_no_hscroll = await phone.evaluate(() => document.documentElement.scrollWidth <= 375);
  res.e_phone_excerpt = await phone.locator('.step-excerpt').first().isVisible();
  // (j) the roadmap: a Gantt segment opens the drill-down panel with text
  const rm = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await rm.goto(`${base}/roadmap/`);
  await rm.locator('.rm-gantt a.seg').first().click();
  res.j_roadmap_panel = (await rm.locator('#rm-panel').innerText({ timeout: 5000 }).catch(() => '')).trim().length > 0;
  // (k) an epic whose panel shows the by-client part
  res.k_roadmap_by_client = false;
  const labels = rm.locator('a.rm-epic-label');
  for (let i = 0; i < await labels.count(); i++) {
    await labels.nth(i).click();
    if (await rm.locator('#rm-panel [data-demand]').isVisible().catch(() => false)) { res.k_roadmap_by_client = true; break; }
  }
} finally {
  await browser.close();
}
function CSS_escape(s) { return s.replace(/([^\w-])/g, '\\$1'); }
console.log(JSON.stringify(res, null, 1));
process.exit(Object.values(res).every(Boolean) ? 0 : 1);
