/* ================================================================
   Daily Cactus extras: small living touches, all paper-craft.
   - living sun: the corner sun turns very slowly
   - logo replay: click the cactus logo and the skater rides again
   - back-to-top ride: a little skater button that rides you back up
   - sparrows: a few fly out of the sun after the intro; one lands on
     the green menu bar, potters about, and flies off if you come close

   TO TURN ANY OF THESE OFF: set it to false below.
   TO REMOVE ALL OF THEM: delete the line marked "cactus extras" in index.html.
   ================================================================ */
const EXTRAS = {
  livingSun: true,
  sunTurnSeconds: 120,   // one full turn; bigger = slower
  logoReplay: true,
  backToTop: true,
  flyingBirds: 3,        // 0 = none. They take off at the skater's paper burst.
  perchedBird: true,     // one of the flock lands on the menu bar
  birdsStartAbove: 0.6,  // how far above the green menu bar the birds enter, in bird heights
  perchSpot: 0.14,       // where the bird sits on the menu bar: 0 = left end, 1 = right end
};

(function () {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const BASE = (document.currentScript && document.currentScript.src.replace(/extras\.js.*$/, "")) || "intro/";
  const load = n => { const im = new Image(); im.src = BASE + n; return im.src; };
  const FLY = ["bf1.webp", "bf2.webp", "bf3.webp", "bf2.webp"].map(load);   // flap cycle
  const GLIDE = load("bf4.webp");
  const PERCH = { stand: load("bp1.webp"), peck: load("bp2.webp"), hop: load("bp3.webp"), look: load("bp4.webp") };
  const SKATE = [1, 3, 4, 5, 6].map(i => load("f" + i + ".webp"));
  const FLY_GEO = { ratio: 567 / 465, ax: 0.562, ay: 0.529 };   // from the cut script
  const PERCH_GEO = { ratio: 518 / 401, ax: 0.593 };
  const q = new URLSearchParams(location.search);
  if (q.get("above")) EXTRAS.birdsStartAbove = Number(q.get("above"));   // testing aid only
  const step = 1000 / 12;                                         // stop-motion steps
  const $ = s => document.querySelector(s);
  const logoH = () => { const l = $(".masthead-cactus"); return l ? l.getBoundingClientRect().height : 100; };

  /* ---------- living sun ---------- */
  function livingSun() {
    const sun = $(".corner-sun"); if (!sun) return;
    // The site's sun image is only a quarter. Swap in the full sun, centred on the page corner,
    // sized so its disc matches the quarter exactly, then turn it slowly.
    const QUARTER_DISC = 0.5413, FULL_DISC = 0.3248;   // disc radius / image width (measured)
    const probe = sun.cloneNode(); probe.style.cssText = "visibility:hidden;position:absolute;left:-9999px";
    function fit() {
      document.body.appendChild(probe);
      const w = probe.getBoundingClientRect().width; probe.remove();
      const full = (QUARTER_DISC * w) / FULL_DISC;
      Object.assign(sun.style, { width: full + "px", maxWidth: "none", left: -full / 2 + "px", top: -full / 2 + "px" });
    }
    sun.src = BASE + "sun-full.webp";
    fit(); addEventListener("resize", fit);
    sun.animate([{ rotate: "0deg" }, { rotate: "360deg" }], { duration: EXTRAS.sunTurnSeconds * 1000, iterations: Infinity });
  }

  /* ---------- logo replay ---------- */
  function logoReplay() {
    const logo = $(".masthead-cactus"); if (!logo || !window.dcIntro) return;
    logo.style.cursor = "pointer"; logo.style.pointerEvents = "auto";
    logo.title = "Ride again";
    logo.addEventListener("click", () => window.dcIntro.replay());
  }

  /* ---------- back-to-top ride ---------- */
  function backToTop() {
    // 30 Nov 2026 (owner): new readers didn't know the skater is a button, so it carries a
    // small "back to top" label; and the ride no longer ends abruptly: it climbs, then
    // rolls off the right edge of the screen and comes back only after the next scroll.
    const b = document.createElement("button");
    b.className = "dc-top"; b.type = "button"; b.setAttribute("aria-label", "Back to top");
    b.title = "Ride back to the top";
    const im = document.createElement("img"); im.src = SKATE[0]; im.alt = "";
    const lab = document.createElement("span"); lab.className = "dc-top-lab"; lab.textContent = "back to top";
    b.appendChild(im); b.appendChild(lab); document.body.appendChild(b);
    let shown = false, riding = false;
    const show = on => { if (on === shown || riding) return; shown = on; b.classList.toggle("on", on); };
    addEventListener("scroll", () => show(scrollY > innerHeight * 1.2), { passive: true });
    b.addEventListener("click", () => {
      if (riding) return; riding = true;
      lab.style.visibility = "hidden";
      const seq = [1, 2, 3, 3, 4, 4, 4, 0, 0, 0];         // crouch, pop, air, then push off
      let i = 0;
      const t = setInterval(() => { im.src = SKATE[seq[Math.min(i, seq.length - 1)]]; i++; }, step * 1.2);
      scrollTo({ top: 0, behavior: "smooth" });
      const up = -(innerHeight - b.offsetHeight - 40);      // climb to near the top of the screen
      const off = b.offsetWidth + 40 + Math.max(14, innerWidth - b.getBoundingClientRect().right);
      b.animate([{ transform: "translate(0, 0)" },
                 { transform: "translate(0, -6px)", offset: .12 },
                 { transform: `translate(0, ${up}px)`, offset: .6 },
                 { transform: `translate(${off}px, ${up}px)` }],
                { duration: 1500, easing: "steps(18, end)", fill: "forwards" }).onfinish = () => {
        clearInterval(t); im.src = SKATE[0];
        b.classList.remove("on"); shown = false;             // hide while off-screen, then reset quietly
        setTimeout(() => { b.getAnimations().forEach(a => a.cancel()); lab.style.visibility = ""; riding = false; }, 300);
      };
    });
  }

  /* ---------- sparrows ---------- */
  function makeBird(cls) {
    const el = document.createElement("img");
    el.className = cls; el.alt = ""; el.setAttribute("aria-hidden", "true");
    return el;
  }

  // Fly one bird along a path in page coordinates. path(p) -> {x, y}; returns a promise.
  function fly(el, size, dur, path, glideAt = []) {
    const w = size * FLY_GEO.ratio;
    el.style.width = w + "px"; el.style.height = size + "px";
    return new Promise(res => {
      let start = null, lastX = null;
      function frame(now) {
        if (start === null) start = now;
        const t = Math.floor((now - start) / step) * step, p = Math.min(1, t / dur);
        const { x, y } = path(p);
        const facing = lastX === null || x >= lastX ? 1 : -1; lastX = x;
        const gliding = glideAt.some(([a, b]) => p >= a && p < b);
        el.src = gliding ? GLIDE : FLY[Math.floor(t / (step * 1.2)) % FLY.length];
        el.style.transform = `translate(${x}px, ${y}px) scale(${facing}, 1) translate(${-w * FLY_GEO.ax}px, ${-size * FLY_GEO.ay}px)`;
        if (p < 1) requestAnimationFrame(frame); else res();
      }
      requestAnimationFrame(frame);
    });
  }

  function flock() {
    const n = EXTRAS.flyingBirds, nav = $("nav#nav");
    const size = Math.max(18, Math.min(40, logoH() * 0.26));          // one size for every bird, always
    const navTop = nav ? nav.getBoundingClientRect().top : innerHeight * 0.3;
    // one shared entry point: just off the left edge, a little above the green menu bar
    const ox = scrollX - size * 2, oy = scrollY + navTop - size * EXTRAS.birdsStartAbove;
    const endX = scrollX + innerWidth * 0.85, endY = scrollY - size * 3, dur = 4200;
    const path = p => ({ x: ox + (endX - ox) * p,
      y: oy + (endY - oy) * Math.pow(p, 1.9) + Math.sin(p * Math.PI * 3) * size * 0.8 * (1 - p) });   // skim, then climb
    const OFF = [[0, 0], [-1.3, -0.7], [-1.4, 0.6], [-2.6, 0], [-2.8, -1.2]];   // a loose little group
    for (let i = 0; i < n; i++) {
      const el = makeBird("dc-bird"); document.body.appendChild(el);
      const [dx, dy] = OFF[i % OFF.length].map(v => v * size);
      const lands = EXTRAS.perchedBird && nav && i === n - 1;       // the last one stays
      setTimeout(() => {
        if (lands) { settle(el, size, ox + dx, oy + dy, nav, (endX - ox) / dur); return; }
        fly(el, size, dur, p => { const q = path(p); return { x: q.x + dx, y: q.y + dy }; },
            [[0.35, 0.5], [0.75, 0.85]]).then(() => el.remove());
      }, i * 90);
    }
  }

  /* the last bird of the group drops out and settles on the menu bar */
  function settle(el, size, sx, sy, nav, speed) {
    const r = nav.getBoundingClientRect();
    const tx = r.left + nav.clientWidth * EXTRAS.perchSpot + scrollX, ty = r.top + scrollY - size * 0.45;
    const dur = Math.max(900, ((tx - sx) / speed) * 1.5);
    fly(el, size, dur, p => ({
      x: sx + (tx - sx) * (1 - (1 - p) * (1 - p)),                  // slows down as it arrives
      y: sy + (ty - sy) * p * p - Math.sin(p * Math.PI) * size * 0.6,
    }), [[0.6, 1]]).then(() => { el.remove(); perch(nav, size); });
  }

  /* one bird swoops down and lands on the green menu bar, then lives there */
  function landOnMenu(el, size, ox, oy) {
    const nav = $("nav#nav");
    const spotX = () => nav.getBoundingClientRect().left + nav.clientWidth * EXTRAS.perchSpot;
    const r = nav.getBoundingClientRect();
    const tx = spotX() + scrollX, ty = r.top + scrollY;   // top edge of the bar
    const mx = (ox + tx) / 2 + innerWidth * 0.12, my = Math.min(oy, ty) - size * 4;
    fly(el, size, 2600, p => ({                          // curved swoop (quadratic)
      x: (1 - p) * (1 - p) * ox + 2 * (1 - p) * p * mx + p * p * tx,
      y: (1 - p) * (1 - p) * oy + 2 * (1 - p) * p * my + p * p * (ty - size * 0.45),
    }), [[0.55, 0.8]]).then(() => { el.remove(); perch(nav, size); });
  }

  function perch(nav, size) {
    const b = makeBird("dc-perch");
    const h = size * (401 / 465), w = h * PERCH_GEO.ratio;   // same paper scale as the flying bird
    Object.assign(b.style, { width: w + "px", height: h + "px" });
    b.src = PERCH.stand; nav.appendChild(b);
    let x = nav.clientWidth * EXTRAS.perchSpot, face = 1, gone = false, timer = 0;
    const draw = (dy = 0) => { b.style.transform = `translate(${x - w * PERCH_GEO.ax}px, ${-h + dy}px) scale(${face}, 1)`; b.style.transformOrigin = `${w * PERCH_GEO.ax}px 100%`; };
    draw();
    const wait = ms => new Promise(r => (timer = setTimeout(r, ms)));
    async function idle() {
      while (!gone) {
        await wait(1200 + Math.random() * 2200); if (gone) return;
        const r = Math.random();
        if (r < 0.35) { b.src = PERCH.peck; await wait(220); b.src = PERCH.stand; await wait(160); b.src = PERCH.peck; await wait(220); b.src = PERCH.stand; }
        else if (r < 0.6) { b.src = PERCH.look; await wait(900 + Math.random() * 600); b.src = PERCH.stand; }
        else if (r < 0.85) {                               // two little hops
          for (let k = 0; k < 2 && !gone; k++) {
            b.src = PERCH.hop; x += face * h * 0.35;
            x = Math.max(w, Math.min(nav.clientWidth - w, x));
            draw(-h * 0.18); await wait(step * 2); draw(); b.src = PERCH.stand; await wait(step * 2);
          }
        } else { face = -face; draw(); }
      }
    }
    idle();
    // Fly off when the pointer comes close, or when tapped; come back later.
    function scare() {
      if (gone) return; gone = true; clearTimeout(timer);
      const br = b.getBoundingClientRect(); b.remove();
      const el = makeBird("dc-bird"); document.body.appendChild(el);
      const sx = br.left + br.width * PERCH_GEO.ax + scrollX, sy = br.bottom + scrollY - size * 0.45;
      const ex = sx + (face > 0 ? 1 : -1) * innerWidth * 0.5, ey = scrollY - size * 2;
      fly(el, size, 1500, p => ({ x: sx + (ex - sx) * p, y: sy + (ey - sy) * Math.pow(p, 0.7) })).then(() => {
        el.remove();
        setTimeout(() => {                                // return from off-screen, land again
          const el2 = makeBird("dc-bird"); document.body.appendChild(el2);
          landOnMenu(el2, size, scrollX - size * 2, scrollY + innerHeight * 0.4);
        }, 15000 + Math.random() * 10000);
      });
      document.removeEventListener("pointermove", near);
    }
    function near(e) {
      const r = b.getBoundingClientRect();
      if (Math.hypot(e.clientX - (r.left + r.width / 2), e.clientY - (r.top + r.height / 2)) < Math.max(70, h * 2)) scare();
    }
    document.addEventListener("pointermove", near, { passive: true });
    b.addEventListener("pointerdown", scare);
  }

  function whenMenuReady(fn) {          // the menu bar is filled in by app.js after the news loads
    let tries = 0;
    const check = () => { const nav = $("nav#nav"); if (nav && nav.children.length) fn(); else if (tries++ < 40) setTimeout(check, 200); };
    check();
  }

  function start() {
    if (EXTRAS.livingSun) livingSun();
    if (EXTRAS.logoReplay) logoReplay();
    if (EXTRAS.backToTop) backToTop();
    if (EXTRAS.flyingBirds > 0) {
      // start the birds at the skater's paper burst (intro.js sends "dc:pop"); fallback if there is no intro
      let started = false;
      const go = () => { if (!started) { started = true; whenMenuReady(flock); } };
      document.addEventListener("dc:pop", go, { once: true });
      setTimeout(go, 4000);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
