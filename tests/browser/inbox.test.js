// v13 mailbox, tested in a real browser with api.github.com faked. Run by hand:
//   EDITIONS=<folder with gh-pages editions> node tests/browser/inbox.test.js
// (needs Playwright; CI has no browser, so this is not part of Tests)
const { chromium } = require("playwright"), http = require("http"), fs = require("fs"), path = require("path"), assert = require("assert");
const SITE = path.join(__dirname, "../../site"), ED = process.env.EDITIONS, OUT = process.env.SHOTS;
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml" };
const dates = fs.readdirSync(ED).filter((f) => /^20/.test(f)).map((f) => f.slice(0, 10)).sort().reverse();
const manifest = JSON.stringify({ editions: dates.map((date, i) => ({ date, edition: dates.length - i, lead: "Lead of " + date })) });
const NEW = dates[0], clock = new Date(NEW + "T04:00:00Z");

async function open(browser, port, opt = {}) {
  const ctx = await browser.newContext({ viewport: { width: opt.w || 1280, height: 850 }, reducedMotion: "reduce" });
  const p = await ctx.newPage(), calls = [];
  p.errors = [];
  p.on("pageerror", (e) => p.errors.push(String(e)));
  await p.clock.install({ time: clock });
  p.api = { status: 201, list: {}, priv: true };
  await p.route("**/*", (rt) => {
    const u = rt.request().url(), h = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" };
    if (u.includes("127.0.0.1")) return rt.continue();
    if (!u.startsWith("https://api.github.com/")) return rt.abort();
    const r = rt.request();
    if (r.method() === "OPTIONS") return rt.fulfill({ status: 204, headers: h });
    calls.push({ method: r.method(), url: u, headers: r.headers(), body: r.postData() });
    if (r.method() === "PUT") return rt.fulfill({ status: p.api.status, headers: h, body: "{}" });
    const m = /contents\/opens\/(.*)$/.exec(u);
    if (m) return p.api.list[m[1]] ? rt.fulfill({ status: 200, headers: h, body: JSON.stringify(p.api.list[m[1]].map((name) => ({ name }))) }) : rt.fulfill({ status: 404, headers: h, body: "{}" });
    return rt.fulfill({ status: 200, headers: h, body: JSON.stringify({ private: p.api.priv }) });
  });
  p.calls = calls;
  p.go = async (q = "") => {
    await p.goto(`http://127.0.0.1:${port}/${q}`);
    await p.waitForSelector(".story .iconbar", { state: "attached", timeout: 8000 })
      .catch(async () => { throw new Error(q + " did not render: " + (await p.textContent("#paper")).slice(0, 120) + p.errors); });
  };
  p.puts = (k) => calls.filter((c) => c.method === "PUT" && c.url.includes(`/contents/${k}`)).map((c) => ({ url: c.url.split("/contents/")[1], text: Buffer.from(JSON.parse(c.body).content, "base64").toString("utf8") }));
  p.connect = async () => {
    await p.go("?connect");
    await p.fill("#inbox-panel input[name=username]", "o/box"); await p.fill("#inbox-panel input[name=password]", "tok");
    await p.click("#inbox-panel button[type=submit]");
    await p.waitForFunction(() => document.querySelector("#inbox-panel .ib-msg").textContent !== "Testing...");
  };
  return p;
}
const click = (p, sel, n = 0) => p.evaluate(([s, i]) => document.querySelectorAll(s)[i].click(), [sel, n]);

const tests = {
  async "not connected: no requests, save is kept, days start counting"(b, port) {
    const p = await open(b, port);
    await p.go(); await p.clock.runFor(12000);
    await click(p, ".ib-save"); await p.clock.runFor(6000);
    assert(await p.isVisible("#inbox-panel"));
    assert.equal(p.calls.length, 0);
    const q = await p.evaluate(() => JSON.parse(localStorage.getItem("cactus.inbox.q")).map((x) => x.path));
    assert(q.some((x) => x === `opens/${NEW.slice(0, 7)}/${NEW}__${NEW}.json`) && q.some((x) => x.startsWith("saves/")), q.join());
    assert.equal(await p.locator("#inbox-line").count(), 0);
    await p.api; p.api.status = 201;                     // connect now: everything waiting is sent
    await p.fill("#inbox-panel input[name=username]", "o/box"); await p.fill("#inbox-panel input[name=password]", "tok");
    await p.click("#inbox-panel button[type=submit]"); await p.waitForTimeout(300); await p.clock.runFor(3000);
    assert(p.puts("saves").length === 1 && p.puts("opens").length === 1);
    return p;
  },
  async "connect: exact headers, private only, token never in the address"(b, port) {
    const p = await open(b, port);
    p.api.priv = false; await p.connect();
    assert.match(await p.textContent("#inbox-panel .ib-msg"), /public/);
    p.api.priv = true; await p.click("#inbox-panel button[type=submit]"); await p.waitForTimeout(300);
    const c = p.calls.find((x) => x.method === "PUT");
    assert.equal(c.url.startsWith("https://api.github.com/repos/o/box/contents/devices/"), true);
    assert.equal(c.headers.authorization, "Bearer tok"); assert.equal(c.headers["x-github-api-version"], undefined);
    assert(!p.url().includes("tok") && !p.url().includes("connect"));
    return p;
  },
  async "save file as printed, undo within 5 seconds, still Saved after reload"(b, port) {
    const p = await open(b, port); await p.connect(); await p.clock.runFor(2000);
    await click(p, ".ib-save", 1); await click(p, ".ib-save", 1); await p.clock.runFor(6000);
    assert.equal(p.puts("saves").length, 0);
    await click(p, ".ib-save", 0); await p.clock.runFor(6000); await p.waitForTimeout(100);
    const [s] = p.puts("saves");
    assert.match(s.url, new RegExp(`^saves/${NEW.slice(0, 7)}/${NEW}__[a-z-]+[0-9a-f]{10}\\.md$`));
    assert.match(s.text, /^---\nkind: news\nfrom: daily-cactus\nid: "[a-z-]+[0-9a-f]{10}"\nedition: /);
    assert(s.text.includes('\nheadline: "') && s.text.includes("\n- ") && !/==|__/.test(s.text.split("---\n").pop()));
    await p.go(); assert.equal(await p.evaluate(() => document.querySelector(".ib-save .ib-lab").textContent), "Saved");
    return p;
  },
  async "votes: sent by themselves, with the reason; the send bar is gone"(b, port) {
    const p = await open(b, port); await p.connect(); await p.clock.runFor(2000);
    await click(p, '.thumbs button[data-vote="up"]', 0); await click(p, '.thumbs button[data-vote="down"]', 1);
    await p.evaluate(() => document.querySelector('.whyrow [data-w="before"]').click());
    await p.clock.runFor(9000); await p.waitForTimeout(100);
    const votes = p.puts("votes").flatMap((f) => JSON.parse(f.text).votes);
    assert.equal(votes.length, 2); assert.equal(votes.find((v) => v.vote === "down").why, "before");
    assert.match(votes[0].sid, /^[a-z-]+-[0-9a-f]{10}$/);
    assert.equal(await p.textContent("#votebar"), "");
    return p;
  },
  async "votes are never deleted: done only hides, a later mailbox gets them all"(b, port) {
    const p = await open(b, port); await p.go();
    await click(p, '.thumbs button[data-vote="up"]', 0); await click(p, '.thumbs button[data-vote="up"]', 1);
    assert.match(await p.textContent("#votebar"), /2 votes/);
    await p.evaluate(() => daily.clearVotes());
    assert.equal(await p.textContent("#votebar"), "");
    const ids = await p.evaluate(() => voteBatch(readVotes()).up.length); assert.equal(ids, 2);
    await p.evaluate(() => { document.querySelector(".story").scrollIntoView(); window.dispatchEvent(new Event("scroll")); });
    await p.clock.runFor(31000);                          // reading time is kept locally too
    assert.equal(p.calls.length, 0);
    await p.connect(); await p.clock.runFor(2000); await p.waitForTimeout(200);
    assert.equal(p.puts("votes").flatMap((f) => JSON.parse(f.text).votes).length, 2);
    assert(p.puts("reading").length >= 1);
    return p;
  },
  async "token refused: reconnect notice, nothing lost, survives reload"(b, port) {
    const p = await open(b, port); await p.connect(); await p.clock.runFor(2000);
    p.api.status = 401; await p.clock.runFor(10000); await p.waitForTimeout(200);
    await click(p, ".ib-save"); await p.clock.runFor(6000);
    assert.match(await p.textContent("#inbox-line"), /reconnecting/);
    await p.go();
    const q = await p.evaluate(() => JSON.parse(localStorage.getItem("cactus.inbox.q")).length);
    assert(q >= 2); p.api.status = 201;
    await p.connect(); await p.waitForTimeout(300);
    assert.equal(await p.evaluate(() => JSON.parse(localStorage.getItem("cactus.inbox.q")).length), 0);
    return p;
  },
  async "days read and the catch-up box use all devices"(b, port) {
    const p = await open(b, port), m = NEW.slice(0, 7), prev = dates[1].slice(0, 7), list = {};
    for (const d of [dates[4], dates[3]]) (list[d.slice(0, 7)] ||= []).push(`${d}__${d}.json`);
    p.api.list = list;
    await p.connect(); await p.clock.runFor(14000); await p.waitForTimeout(200);
    const box = await p.textContent("#catchup");
    assert.match(box, /You missed 2 papers/); assert(box.includes("Lead of " + dates[1]));
    const opt = await p.evaluate((d) => [...document.querySelectorAll("#datepick option")].find((o) => o.value === d).text, dates[2]);
    assert(opt.startsWith("\u25cb "));
    assert.match(await p.textContent("#inbox-line"), /so far: \d+ read on the day/);
    if (OUT) await p.screenshot({ path: path.join(OUT, "catchup.png") });
    return p;
  },
  async "reading log counts seconds and clicks"(b, port) {
    const p = await open(b, port); await p.connect(); await p.clock.runFor(2000);
    await p.evaluate(() => { document.querySelector("#inbox-panel")?.remove(); document.querySelector(".story").scrollIntoView(); window.dispatchEvent(new Event("scroll")); });
    await p.clock.runFor(31000); await p.waitForTimeout(100);
    const r = p.puts("reading"); assert.equal(r.length, 1);
    const x = JSON.parse(r[0].text); assert(Object.values(x.cards).some((c) => c.s >= 10), JSON.stringify(x));
    return p;
  },
  async "podcast: copies the day's plain link, hidden when that page is missing"(b, port) {
    const p = await open(b, port, { w: 360 });
    await p.context().grantPermissions(["clipboard-read", "clipboard-write"]);
    await p.go(); await p.waitForSelector(".pod-go");
    assert.equal(await p.getAttribute(".pod-go", "href"), "https://notebooklm.google.com/");
    await p.evaluate(() => document.querySelector(".pod-go").removeAttribute("href")); await p.click(".pod-go");
    assert.equal(await p.evaluate(() => navigator.clipboard.readText()), `http://127.0.0.1:${port}/listen/${NEW}.html`);
    assert(await p.isVisible(".pod-how"));
    assert(!(await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)));
    if (OUT) await p.screenshot({ path: path.join(OUT, "podcast.png") });
    await p.go(`?date=${dates[3]}`); await p.waitForTimeout(300);
    assert(!(await p.isVisible("#podbar")));
    return p;
  },
  async "buttons in one row, no sideways scroll, all editions render"(b, port) {
    let last;
    for (const w of [360, 390, 1280]) await Promise.all(["2026-06-18", "2026-06-24", "2026-12-30", NEW].filter((d) => dates.includes(d)).map(async (d) => {
      const p = last = await open(b, port, { w }); await p.go(`?date=${d}`);
      const r = await p.evaluate(() => {
        document.querySelectorAll(".card-toggle:not(.card-toggle-bottom)").forEach((t, i) => { if (i < 4) t.click(); });
        const bars = [...document.querySelectorAll(".iconbar")].filter((x) => x.getBoundingClientRect().height > 0).slice(0, 4);
        return { rows: bars.map((x) => new Set([...x.querySelectorAll(".ib")].map((i) => Math.round(i.getBoundingClientRect().top))).size),
                 n: bars[0]?.querySelectorAll(".ib").length, wide: document.documentElement.scrollWidth > innerWidth, foot: document.querySelector("#colophon").textContent };
      });
      assert(r.rows.every((n) => n === 1), `${w} ${d} ${JSON.stringify(r)}`); assert(!r.wide, `${w} ${d} overflows`);
      assert(!/by hand|failed/.test(r.foot), r.foot); assert.deepEqual(p.errors, []);
      if (OUT && w === 390 && d === NEW) await p.locator(".lead-wrap").screenshot({ path: path.join(OUT, "lead390.png") });
    }));
    return last;
  },
};
const srv = http.createServer((q, r) => {
  let u = decodeURIComponent(q.url.split("?")[0]); if (u === "/") u = "/index.html";
  if (u === "/editions/index.json") { r.setHeader("content-type", "application/json"); return r.end(manifest); }
  if (u === `/listen/${NEW}.html`) return r.end("ok");
  const f = u.startsWith("/editions/") ? path.join(ED, path.basename(u)) : path.join(SITE, u);
  fs.readFile(f, (e, b) => { if (e) { r.statusCode = 404; return r.end(); } r.setHeader("content-type", types[path.extname(f)] || "application/octet-stream"); r.end(b); });
}).listen(0, async () => {
  const b = await chromium.launch(); let bad = 0;
  await Promise.all(Object.entries(tests).map(async ([name, fn]) => {
    try { const p = await fn(b, srv.address().port); assert.deepEqual(p.errors, []); console.log("ok   ", name); }
    catch (e) { bad++; console.log("FAIL ", name, "\n     ", String(e.stack).split("\n").slice(0, 6).join("\n      ")); }
  }));
  await b.close(); srv.close(); process.exit(bad ? 1 : 0);
});
