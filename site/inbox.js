/* v13 private mailbox: saves, days read, votes and a reading log.
   The page is a public static file with nowhere private to write, so a connected device
   writes small files into a PRIVATE GitHub repo with a token that reaches only that repo.
   Repo name and token live in this browser's storage only (never in code or the address).
   Not connected: nothing leaves the device and no request is made. See docs/V13_PLAN.md. */
(() => {
  const params = new URLSearchParams(location.search);
  const OFF = params.get("trial") || params.get("fixture");
  const K = { cfg: "cactus.inbox.cfg", q: "cactus.inbox.q", opens: "cactus.opens.v1", saved: "cactus.saved.v1",
              dev: "cactus.device", hide: "cactus.catchup.hide", bad: "cactus.inbox.bad" };
  const get = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch (e) { return d; } };
  const set = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private mode */ } };
  const cfg = () => get(K.cfg, null);
  const ist = (ms) => new Date((ms ?? Date.now()) + 5.5 * 3600e3).toISOString();      // Indian clock
  const today = () => ist().slice(0, 10);
  const rand = () => Math.random().toString(36).slice(2, 8);
  let device = get(K.dev, null);
  if (!device) { device = rand(); set(K.dev, device); }
  const clean = (t) => stripMarkers(t).replace(/\s+/g, " ").trim();

  // ---------- GitHub ----------
  const b64 = (s) => { let b = ""; for (const x of new TextEncoder().encode(s)) b += String.fromCharCode(x); return btoa(b); };
  const api = (c, path, opt = {}) => fetch(`https://api.github.com/repos/${c.repo}${path}`, {
    cache: "no-store", ...opt,
    headers: { Authorization: `Bearer ${c.token}`, Accept: "application/vnd.github+json",
               ...(opt.body ? { "Content-Type": "application/json" } : {}) } });
  let refusals = 0;
  async function put(c, path, text) {
    const r = await api(c, `/contents/${path}`, { method: "PUT", body: JSON.stringify({ message: "inbox", content: b64(text) }) });
    if (r.status === 201 || r.status === 200 || r.status === 422) { refusals = 0; return "sent"; }   // 422: already there
    if (r.status === 401 || r.status === 404) return "reconnect";
    if (r.status === 403 && !r.headers.get("Retry-After") && ++refusals >= 3) return "reconnect";
    return "retry";
  }
  let sending = false;
  async function flush() {
    const c = cfg();
    if (OFF || !c || sending || get(K.bad, false)) return;
    sending = true;
    try {
      for (let q = get(K.q, []); q.length; q = get(K.q, [])) {
        const item = q[0], res = await put(c, item.path, item.text);
        if (res === "sent") { set(K.q, get(K.q, []).filter((x) => x.path !== item.path)); continue; }
        if (res === "reconnect") { set(K.bad, true); notice(); } else setTimeout(flush, 60000);
        break;
      }
    } catch (e) { setTimeout(flush, 60000); }
    sending = false;
  }
  function enqueue(path, text, replaces) {      // `replaces`: unsent files this one makes pointless
    const q = get(K.q, []).filter((x) => x.path !== path && !(replaces && x.path.startsWith(replaces)));
    q.push({ path, text });
    while (q.length > 400) {                     // full: reading logs go first, never saves or votes
      const i = q.findIndex((x) => x.path.startsWith("reading/"));
      q.splice(i < 0 ? 0 : i, 1);
    }
    set(K.q, q);
    flush();
  }

  // ---------- connect panel ----------
  function panel(msg) {
    document.getElementById("inbox-panel")?.remove();
    const d = document.createElement("dialog"), c = cfg();
    d.id = "inbox-panel";
    d.innerHTML = `<form method="post" action="#">
      <h3>${c ? "Mailbox" : "Connect this device"}</h3>
      <p>${esc(msg || "Saves, votes and the days you read go to your own private GitHub repository. Nothing is sent anywhere else.")}</p>
      <label>Private repository<input name="username" autocomplete="username" placeholder="owner/name" required value="${esc(c ? c.repo : "")}"></label>
      <label>Token<input name="password" type="password" autocomplete="current-password" required value="${esc(c ? c.token : "")}"></label>
      <p class="ib-msg" role="status"></p>
      <div class="ib-row"><button type="submit">Test and save</button>
      ${c ? '<button type="button" data-do="off">Disconnect</button>' : ""}<button type="button" data-do="close">Close</button></div></form>`;
    document.body.appendChild(d);
    const say = (t) => { d.querySelector(".ib-msg").textContent = t; };
    d.querySelector('[data-do="close"]').onclick = () => d.close();
    const off = d.querySelector('[data-do="off"]');
    if (off) off.onclick = () => { localStorage.removeItem(K.cfg); set(K.bad, false); d.close(); refresh(); };
    d.querySelector("form").onsubmit = async (e) => {
      e.preventDefault();
      const f = e.target, n = { repo: f.username.value.trim().replace(/^https:\/\/github\.com\//, "").replace(/\/$/, ""),
                                token: f.password.value.trim() };
      if (!/^[\w.-]+\/[\w.-]+$/.test(n.repo)) return say("Write the repository as owner/name.");
      say("Testing...");
      try {
        const r = await api(n, "");
        if (r.status === 401) return say("GitHub does not accept this token.");
        if (!r.ok) return say("This token cannot see that repository.");
        if ((await r.json()).private !== true) return say("That repository is public. Use a private one.");
        refusals = 0;
        const w = await put(n, `devices/${device}-${Date.now()}.json`, JSON.stringify({ device, at: ist().slice(0, 19) + "+05:30" }));
        if (w !== "sent") return say("The token can read but not write. Give it Contents: read and write.");
      } catch (x) { return say("Could not reach GitHub. Check the connection and try again."); }
      set(K.cfg, n); set(K.bad, false);
      say("Connected. A test file was written.");
      history.replaceState(null, "", location.pathname);
      sendVotes(); flush(); refresh();
      setTimeout(() => d.close(), 1500);
    };
    d.showModal();
  }
  function notice() {
    const el = document.getElementById("inbox-line");
    if (el && cfg() && get(K.bad, false)) {
      el.innerHTML = `The mailbox needs reconnecting; nothing is lost. <button type="button">Reconnect</button>`;
      el.querySelector("button").onclick = () => panel("GitHub refused the saved token. It may have expired.");
    }
  }

  // ---------- days read ----------
  const OPEN_SECONDS = 10;
  let ed = null, opens = get(OFF ? "-" : K.opens, {});            // {paper date: first day it was opened}
  function markOpen(date) {
    if (opens[date]) return;
    opens[date] = today();
    set(K.opens, opens);
    enqueue(`opens/${date.slice(0, 7)}/${date}__${opens[date]}.json`, JSON.stringify({ paper: date, opened: opens[date], device }));
    days();
  }
  async function pullOpens() {                                      // what the other devices know
    const c = cfg();
    if (!c || get(K.bad, false)) return;
    const m = today().slice(0, 7), prev = new Date(Date.UTC(+m.slice(0, 4), +m.slice(5) - 2, 1)).toISOString().slice(0, 7);
    for (const month of [prev, m]) {
      try {
        const r = await api(c, `/contents/opens/${month}`);
        if (!r.ok) continue;
        for (const f of await r.json()) {
          const x = /^(\d{4}-\d\d-\d\d)__(\d{4}-\d\d-\d\d)\.json$/.exec(f.name);
          if (x && (!opens[x[1]] || x[2] < opens[x[1]])) opens[x[1]] = x[2];
        }
      } catch (e) { return; }
    }
    set(K.opens, opens);
    days();
  }
  function days() {
    const known = Object.keys(opens).sort(), bar = document.getElementById("datebar");
    if (!bar || !known.length || (!cfg() && known.length < 2)) return;
    const papers = (window.daily.editions || []).filter((e) => e.date >= known[0]);
    const unread = papers.filter((e) => !opens[e.date] && e.date < today());
    const month = today().slice(0, 7), here = papers.filter((e) => e.date.startsWith(month));
    const onDay = here.filter((e) => opens[e.date] === e.date).length;
    const later = here.filter((e) => opens[e.date] && opens[e.date] !== e.date).length;
    const missed = unread.filter((e) => e.date.startsWith(month)).reverse();
    let el = document.getElementById("inbox-line");
    if (!el) { el = document.createElement("p"); el.id = "inbox-line"; bar.after(el); }
    const name = new Date(today()).toLocaleDateString("en-GB", { month: "long", timeZone: "UTC" });
    el.innerHTML = `${name} so far: ${onDay} read on the day` + (later ? ` &middot; ${later} later` : "") + ` &middot; ${missed.length} missed` +
      (missed.length ? ": " + missed.map((e) => `<a href="?date=${e.date}">${+e.date.slice(8)}</a>`).join(", ") : "");
    const sel = document.getElementById("datepick");
    if (sel) for (const o of sel.options) {
      const mark = unread.some((e) => e.date === o.value);
      if (mark !== o.text.startsWith("\u25cb ")) o.text = mark ? "\u25cb " + o.text : o.text.replace(/^\u25cb /, "");
    }
    catchUp(unread);
    notice();
  }
  function catchUp(unread) {
    document.getElementById("catchup")?.remove();
    const eds = window.daily.editions || [], week = eds.slice(0, 7).map((e) => e.date);
    const hide = get(K.hide, "");
    const rows = unread.filter((e) => week.includes(e.date) && e.date > hide && (!ed || e.date !== ed.date));
    if (!rows.length || !ed || !eds[0] || ed.date !== eds[0].date) return;       // only on the newest paper
    const box = document.createElement("div");
    box.id = "catchup"; box.className = "alsotop";
    box.innerHTML = `<b>You missed ${rows.length} paper${rows.length > 1 ? "s" : ""}</b><button type="button" aria-label="Hide">&times;</button><ul>` +
      rows.map((e) => `<li><a href="?date=${esc(e.date)}">${+e.date.slice(8)} ${new Date(e.date).toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" })}</a>: ${esc(e.lead || "")}</li>`).join("") + "</ul>";
    box.querySelector("button").onclick = () => { set(K.hide, rows[0].date); box.remove(); };
    document.getElementById("paper").prepend(box);
  }

  // ---------- votes ----------
  let voteT;
  function sendVotes() {
    if (!cfg() || OFF) return;
    const all = get(VOTE_KEY, []), fresh = all.filter((v) => !v.sent);
    if (!fresh.length) return renderVoteBar();
    for (let i = 0; i < fresh.length; i += 100)
      enqueue(`votes/${today().slice(0, 7)}/${ist().slice(0, 19).replace(/:/g, "")}-${rand()}.json`,
        JSON.stringify({ v: 3, votes: fresh.slice(i, i + 100).map(({ id, sid, vote, why, h, date, at }) => ({ id, sid, vote, why, h, date, at })) }));
    fresh.forEach((v) => { v.sent = 1; });
    set(VOTE_KEY, all);
    renderVoteBar();
  }
  window.daily.onVote = function (btn, vote) {
    const card = window.daily.cards?.[btn.closest(".story")?.id];
    const patch = (x) => { const all = get(VOTE_KEY, []), v = all.find((y) => y.id === vote.id); if (v) { Object.assign(v, x); delete v.sent; set(VOTE_KEY, all); } };
    patch({ sid: card?.s.id });
    clearTimeout(voteT); voteT = setTimeout(sendVotes, 8000);
    if (vote.vote !== "down") return;
    const row = document.createElement("div");
    row.className = "whyrow";
    row.innerHTML = `<button type="button" data-w="before">Read this before</button><button type="button" data-w="taste">Not for me</button>`;
    row.onclick = (e) => { const w = e.target.dataset?.w; if (w) { patch({ why: w }); row.remove(); clearTimeout(voteT); voteT = setTimeout(sendVotes, 1500); } };
    btn.closest(".iconbar").after(row);
    setTimeout(() => row.remove(), 7500);
  };
  window.daily.inboxOn = () => Boolean(cfg()) && !OFF;

  // ---------- save button ----------
  const pending = {};
  function note(c) {
    const s = c.s, q = (v) => JSON.stringify(clean(v));
    const line = (k, v) => (v ? `${k}: ${q(v)}\n` : "");
    const body = Array.isArray(s.points) && s.points.length
      ? [clean(s.hook), "", ...s.points.map((p) => "- " + clean(p))].join("\n") : clean(s.summary);
    return `---\nkind: news\nfrom: daily-cactus\nid: ${q(s.id || c.fb)}\nedition: ${c.date}\nsaved_at: ${ist().slice(0, 19)}+05:30\n` +
      line("headline", s.headline) + line("source", s.source) + line("url", s.url) +
      line("section", SECTION_NAMES[slugFromId(s) || c.slug] || c.slug) + line("where", s.where) +
      line("running_story", s.storyline && s.storyline.name) + line("running_story_id", s.storyline && s.storyline.id) + line("key_stat", s.key_stat) + `---\n${body}\n`;
  }
  window.daily.save = function (btn) {
    const card = window.daily.cards?.[btn.closest(".story")?.id], lab = btn.querySelector(".ib-lab");
    if (!card) return;
    const key = `${card.date}__${String(card.s.id || card.fb).replace(/[^\w-]+/g, "-")}`, saved = get(K.saved, []);
    if (pending[key]) { clearTimeout(pending[key]); delete pending[key]; lab.textContent = "Save"; btn.classList.remove("on"); return; }
    if (saved.includes(key)) return;
    lab.textContent = "Saved"; btn.classList.add("on");
    const text = note(card);
    pending[key] = setTimeout(() => {                                // 5 seconds to change your mind
      delete pending[key];
      set(K.saved, [...get(K.saved, []), key].slice(-1000));
      enqueue(`saves/${card.date.slice(0, 7)}/${key}.md`, text);
    }, 5000);
    if (!cfg()) panel("Kept on this device. Connect your private mailbox once, and this and every later save goes to your notes.");
  };

  // ---------- reading log (kept on the device until a mailbox is connected) ----------
  let visit = null, lastAct = Date.now();
  ["scroll", "pointerdown", "keydown", "mousemove", "touchstart"].forEach((n) =>
    addEventListener(n, () => { lastAct = Date.now(); }, { passive: true }));
  function tick() {
    if (!ed || OFF || document.visibilityState !== "visible") return;
    visit.sec += 1;
    if (visit.sec === OPEN_SECONDS) markOpen(ed.date);
    if (Date.now() - lastAct > 60000) return;
    const H = innerHeight, on = [];
    for (const [id, c] of Object.entries(window.daily.cards || {})) {
      const el = document.getElementById(id);
      if (!el) continue;
      const r = el.getBoundingClientRect(), seen = Math.min(r.bottom, H) - Math.max(r.top, 0);
      if (r.height && seen > 0 && (seen >= 0.6 * r.height || seen >= 0.6 * H)) on.push([el, c]);
    }
    for (const [el, c] of on) {
      const x = (visit.cards[c.s.id || c.fb] ||= { s: 0, p: c.place });
      x.s = Math.round((x.s + 1 / on.length) * 10) / 10;
      if (el.classList.contains("open")) x.o = 1;
      visit.dirty = true;
    }
    if (visit.sec === 30 || visit.sec === 120 || (visit.sec > 120 && visit.sec % 300 === 0)) sendReading();
  }
  function sendReading() {
    if (!visit || !visit.dirty || visit.sec < OPEN_SECONDS) return;
    const base = `reading/${ed.date.slice(0, 7)}/${ed.date}__${device}-${visit.id}__`;
    visit.dirty = false;
    enqueue(`${base}${String(++visit.n).padStart(2, "0")}.json`,
      JSON.stringify({ paper: ed.date, device, visit: visit.id, n: visit.n, on: today(), seconds: visit.sec, cards: visit.cards }), base);
  }
  document.addEventListener("click", (e) => {
    const a = e.target.closest?.("a[href^='http'],a[href^='claude:']"), c = a && window.daily.cards?.[a.closest(".story")?.id];
    if (!c || !visit) return;
    (visit.cards[c.s.id || c.fb] ||= { s: 0, p: c.place }).l = 1;
    visit.dirty = true;
  }, true);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") { sendVotes(); sendReading(); }
  });

  // ---------- start ----------
  function refresh() {
    renderVoteBar(); days(); pullOpens();
    const saved = new Set(get(K.saved, []));
    for (const [id, c] of Object.entries(window.daily.cards || {})) {
      const b = document.getElementById(id)?.querySelector(".ib-save");
      if (b && saved.has(`${c.date}__${String(c.s.id || c.fb).replace(/[^\w-]+/g, "-")}`)) { b.classList.add("on"); b.querySelector(".ib-lab").textContent = "Saved"; }
    }
  }
  document.addEventListener("dc:edition", (e) => {
    if (OFF) return;
    sendReading();
    ed = e.detail;
    visit = { id: rand(), n: 0, sec: 0, cards: {}, dirty: false };
    refresh();
  });
  if (!OFF) {
    navigator.storage?.persist?.().catch(() => {});     // ask the browser not to clear votes and saves
    setInterval(tick, 1000);
    addEventListener("DOMContentLoaded", () => { sendVotes(); flush(); if (params.has("connect")) panel(); });
  }
})();
