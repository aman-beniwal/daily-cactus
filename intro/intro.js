/* ================================================================
   Daily Cactus intro: a paper cactus skates in on one straight line
   along the logo's base, stops on the logo and pops into it.
   (1 Dec 2026: the old ollie arc lifted the head off the top of phone
   screens, so the ride is now flat, with no jump and no tilt.) Plays on every page load (~2.2 s).
   The page is readable the whole time.

   TO REMOVE IT: delete the three lines marked "cactus intro" in
   index.html (or delete this intro/ folder).
   TO MOVE OR RESIZE THE LOGO: just change the logo in style.css.
   The intro measures the logo on each load and follows it.
   TO TUNE IT: change SETTINGS below.
   ================================================================ */
const SETTINGS = {
  enabled: true,
  skaterSize: 1.15,    // skater height, x logo height. ONE size for the whole ride (30 Nov 2026:
                       // it used to ride in at 1.7 and shrink to 1.15 mid-air, which looked wrong)
                       // 1 Dec 2026: 1.35 -> 1.15, and capped so the head never leaves the screen
  topGap: 8,           // px the skater's head always keeps from the top of the screen
  speed: 1,            // 1 = normal, 2 = twice as fast, 0.5 = half speed
  fps: 12,             // stop-motion steps per second
  swingSun: true,      // sun swings into its corner
};

(function () {
  const root = document.documentElement;
  const done = () => root.classList.remove("dc-intro");
  // Respect the device's "reduce motion" accessibility setting (motion sickness, vestibular issues).
  if (!SETTINGS.enabled || matchMedia("(prefers-reduced-motion: reduce)").matches) { done(); return; }
  const slowTest = Number(new URLSearchParams(location.search).get("slow")) || 1;   // testing aid only
  const SPEED = SETTINGS.speed / slowTest;

  const BASE = (document.currentScript && document.currentScript.src.replace(/intro\.js.*$/, "")) || "intro/";
  const FRAMES = [1, 2, 3, 4, 5, 6, 7, 8].map(i => BASE + "f" + i + ".webp");
  const ANCHOR_X = 0.4387;           // board centre, as a share of frame width (from cut_sprites.py)
  const FRAME_RATIO = 285 / 320;     // frame width / height
  const STEP = 1000 / SETTINGS.fps;
  const BITS = ["#C66636", "#E3A44B", "#678849", "#EFE5CF", "#C4432B", "#2A461D"];
  const imgs = FRAMES.map(src => { const im = new Image(); im.src = src; return im; });

  function ready(fn) {
    const logo = document.querySelector(".masthead-cactus");
    const word = document.querySelector(".wordmark");
    if (!logo || !word) { done(); return; }
    const all = [logo, word, ...imgs];
    let left = all.filter(im => !im.complete).length;
    if (!left) return fn(logo, word);
    all.forEach(im => { if (!im.complete) im.addEventListener("load", () => { if (--left === 0) fn(logo, word); }, { once: true }); });
    setTimeout(() => { if (left > 0) { left = -1; done(); } }, 2500);   // slow network: just show the page
  }

  let running = false;
  function run(logo, word, replay) {
    if (running) return; running = true;
    const sun = document.querySelector(".corner-sun");
    const sx = scrollX, sy = scrollY;
    const L = logo.getBoundingClientRect(), Wr = word.getBoundingClientRect();
    logo.style.animation = "none"; logo.style.visibility = "hidden";   // hold the logo until the pop

    // One straight line: ride in along the logo's base, stop on the logo, pop.
    const landY = L.bottom + sy;                         // pot bottom = the ride line
    const landX = L.left + L.width / 2 + sx;
    // One size for the whole ride, never taller than the room above the ride line.
    const H = Math.max(12, Math.min(L.height * SETTINGS.skaterSize, landY - sy - SETTINGS.topGap));
    // Enter from the screen edge on the logo's outer side, so the skater never crosses the title.
    const logoRight = (L.left + L.width / 2) >= (Wr.left + Wr.width / 2);
    const dir = logoRight ? -1 : 1;                      // -1 = moving left (sprite mirrored)
    const startX = logoRight ? sx + innerWidth + H * 0.6 : sx - H * 0.6;

    const sk = document.createElement("img");
    sk.className = "dc-skater"; sk.alt = ""; sk.setAttribute("aria-hidden", "true");
    sk.src = FRAMES[0];
    document.body.appendChild(sk);

    const T = { ride: 1150, brake: 200, tada: 300, puff: 340 };
    for (const k in T) T[k] /= SPEED;
    const t1 = T.ride, t2 = t1 + T.brake, t3 = t2 + T.tada, t4 = t3 + T.puff;
    const ease = x => 1 - Math.pow(1 - x, 2);           // slows down as it reaches the logo
    const step = STEP / SPEED;
    let start = null, raf = 0, finished = false, popped = false;

    function setPose(i) { if (sk.dataset.f != i) { sk.src = FRAMES[i - 1]; sk.dataset.f = i; } }
    // (x, y) = board bottom-centre on the page; h = skater height; mirrored when moving left
    function place(x, y, h, sqY = 1) {
      const w = h * FRAME_RATIO;
      sk.style.width = w + "px"; sk.style.height = h + "px";
      sk.style.transform = `translate(${x}px, ${y}px) scale(${dir}, ${sqY}) translate(${-w * ANCHOR_X}px, ${-h}px)`;
    }

    function frame(now) {
      if (start === null) start = now;
      const t = Math.floor((now - start) / step) * step;          // stepped time: stop-motion feel
      if (t < t1) {                                                  // ride in on one line, pushing
        const p = t / t1;
        place(startX + (landX - startX) * ease(p), landY, H);
        setPose(p > 0.8 ? 1 : Math.floor(t / (125 / SPEED)) % 2 ? 1 : 2);
      } else if (t < t2) {                                           // brake on the logo, small squash
        place(landX, landY, H, 0.92); setPose(3);
      } else if (t < t3) {                                           // ta-da
        place(landX, landY, H); setPose(8);
      } else if (t < t4) {                                           // paper puff, becomes the logo
        if (!popped) { popped = true; puff(landX, landY - L.height * 0.55, H); revealLogo(); }
        const p = (t - t3) / T.puff;
        place(landX, landY, H * Math.max(0.01, 1 - p * 1.6)); sk.style.opacity = Math.max(0, 1 - p * 2);
      } else { finish(); return; }
      raf = requestAnimationFrame(frame);
    }

    function revealLogo() {
      root.classList.remove("dc-intro");
      logo.style.visibility = "";
      document.dispatchEvent(new Event("dc:pop"));          // extras.js starts the birds here
      logo.animate([{ transform: "scale(.3) translateY(12px)", opacity: 0 },
                    { transform: "scale(1.12)", opacity: 1, offset: .6 },
                    { transform: "scale(1)", opacity: 1 }],
                   { duration: 420 / SPEED, easing: "steps(6, end)" });
    }

    function puff(cx, cy, size) {
      for (let i = 0; i < 14; i++) {
        const b = document.createElement("div");
        b.className = "dc-bit";
        Object.assign(b.style, { width: 4 + Math.random() * 7 + "px", height: 3 + Math.random() * 6 + "px",
          left: cx + "px", top: cy + "px", background: BITS[i % BITS.length] });
        document.body.appendChild(b);
        const a = Math.random() * Math.PI * 2, d = size * (0.35 + Math.random() * 0.45);
        b.animate([{ transform: "translate(0,0) rotate(0)", opacity: 1 },
                   { transform: `translate(${Math.cos(a) * d}px, ${Math.sin(a) * d * 0.7 + size * 0.25}px) rotate(${Math.random() * 540 - 270}deg)`, opacity: 0 }],
                  { duration: (520 + Math.random() * 260) / SPEED, easing: "steps(8, end)" }).onfinish = () => b.remove();
      }
    }

    function sunIn() {
      if (!sun) return;
      sun.style.animation = "none"; sun.style.visibility = "visible";
      if (SETTINGS.swingSun)
        sun.animate([{ transform: "translate(-30%, -30%) scale(.55)" }, { transform: "none" }],
                    { duration: 900 / SPEED, easing: "steps(10, end)" });
    }

    function finish() {
      if (finished) return; finished = true;
      cancelAnimationFrame(raf); sk.remove();
      if (!popped) revealLogo();
      done(); running = false;
    }

    document.addEventListener("pointerdown", finish, { once: true });   // a tap ends it early
    if (!replay) sunIn();
    raf = requestAnimationFrame(frame);
  }

  // Replay hook (used by extras.js when the logo is clicked)
  window.dcIntro = { replay: () => ready((l, w) => run(l, w, true)) };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => ready(run));
  else ready(run);
})();
