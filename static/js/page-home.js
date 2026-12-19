/* ==========================================================================
   page-home.js — behaviour of the home page
   1. starts the 3D car in the hero
   2. verdict chips: change the colour of the glow under the car
   3. "Exemple réel" card: real call to POST /api/evaluate
   4. stats strip: real numbers from GET /api/about (with count-up)
   The page still works if any of these fail (the HTML already has fallbacks).
   ========================================================================== */
import { api, icon, fmtMAD, escapeHtml, hydrateIcons, setupReveal, motion } from "/moroccan-used-cars-ai/static/js/common.js";

/* Verdict text (from the API) -> key used by car3d.js and CSS classes */
const VERDICT_KEY = { "Bonne affaire": "good", "Prix correct": "fair", "Trop cher": "bad" };
const VERDICT_ICON = { good: "check-circle", fair: "info", bad: "x-circle" };

/* Short explanation shown under the chips (same rules as chatbot/tools.py) */
const VERDICT_HELP = {
  good: "Bonne affaire : le prix demandé est sous la fourchette où se trouvent 80 % des voitures comparables.",
  fair: "Prix correct : le prix demandé est dans la fourchette normale du marché pour cette voiture.",
  bad: "Trop cher : le prix demandé dépasse la fourchette haute. Négociez ou cherchez ailleurs.",
};
const DEFAULT_HELP = "Touchez un verdict pour voir sa zone de prix.";

/* A do-nothing scene, used until (or if) the 3D scene is ready */
let scene = { setVerdict() {}, pulse() {} };

/* ---------- 1. 3D car ---------- */
// Dynamic import: if Three.js / WebGL fails, the rest of the page keeps working.
async function startScene() {
  const host = document.getElementById("hero-3d");
  if (!host) return;
  try {
    const { createCarScene } = await import("/moroccan-used-cars-ai/static/js/car3d.js");
    scene = createCarScene(host, { variant: "hero" });
    scene.setVerdict(baseVerdict());          // apply a verdict chosen before the scene was ready
  } catch (err) {
    console.warn("Scène 3D indisponible :", err);
    host.classList.add("no-webgl");           // CSS fallback: soft amber glow
  }
}

/* ---------- 2. Verdict chips ---------- */
const chips = [...document.querySelectorAll(".chip[data-verdict]")];
const help = document.getElementById("chip-help");
let selected = null;        // verdict chosen by a click (stays until clicked again)
let liveVerdict = null;     // verdict of the live example (used as default glow colour)

/** The colour the glow returns to when no chip is hovered. */
function baseVerdict() { return selected || liveVerdict || "neutral"; }

/** Show a verdict on the car (temporary preview on hover/focus). */
function preview(v) {
  zone(v);
  scene.setVerdict(v);
  scene.pulse();
  help.textContent = VERDICT_HELP[v];
}

/** Highlight the part of the price scale that matches a verdict (null = none). */
function zone(v) { document.querySelector(".scale")?.setAttribute("data-zone", v || ""); }

/** Go back to the selected / default state. */
function restore() {
  zone(selected);
  scene.setVerdict(baseVerdict());
  help.textContent = selected ? VERDICT_HELP[selected] : DEFAULT_HELP;
}

for (const chip of chips) {
  const v = chip.dataset.verdict;
  chip.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") preview(v); });
  chip.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") restore(); });
  chip.addEventListener("focus", () => preview(v));
  chip.addEventListener("blur", restore);
  // click / Enter / Space: select (or unselect) this verdict
  chip.addEventListener("click", () => {
    selected = selected === v ? null : v;
    chips.forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.verdict === selected)));
    zone(selected);
    scene.setVerdict(baseVerdict());
    scene.pulse();
    help.textContent = selected ? VERDICT_HELP[selected] : DEFAULT_HELP;
  });
}

/* ---------- 3. Live example card ---------- */
const EXAMPLE = {
  brand: "Volkswagen", model: "GOLF 7", year: 2016, mileage_km: 180000,
  fuel: "Diesel", gearbox: "Manual", asking_price: 150000,
};

/** "GOLF 7" -> "Golf 7" (dataset model names are often in capitals) */
const niceName = (s) => String(s).toLowerCase().replace(/\b\p{L}/gu, (c) => c.toUpperCase());

async function loadExample() {
  const card = document.querySelector(".hero-example");
  const body = document.getElementById("example-body");
  if (!card || !body) return;
  try {
    const r = await api("/api/evaluate", { method: "POST", body: EXAMPLE });
    const key = VERDICT_KEY[r.verdict] || "fair";
    const sign = r.diff_pct > 0 ? "+" : "";
    const km = Number(EXAMPLE.mileage_km).toLocaleString("fr-FR").replace(/\u202f|\u00a0/g, " ");

    // all values coming from the server are escaped before going into HTML
    // price scale: the normal range fills the middle half, so the three zones are always visible
    const at = (price) => `${Math.min(96, Math.max(4, 25 + 50 * (price - r.low) / (r.high - r.low))).toFixed(1)}%`;
    body.innerHTML = `
      <div class="example-top">
        <div>
          <p class="example-car">${escapeHtml(EXAMPLE.brand)} ${escapeHtml(niceName(EXAMPLE.model))} · ${EXAMPLE.year}</p>
          <p class="example-meta">${km} km · Diesel · Manuelle</p>
        </div>
        <p class="example-answer"><strong>${escapeHtml(r.decision)}</strong><span>${icon(VERDICT_ICON[key])} ${escapeHtml(r.verdict)}, écart ${sign}${Math.round(r.diff_pct)} %</span></p>
      </div>
      <div class="scale" data-zone="">
        <span class="scale-mark scale-fair" style="left:${at(r.fair_price)}">Juste prix <b>${fmtMAD(r.fair_price)}</b></span>
        <div class="scale-bar"><i class="z-good"></i><i class="z-fair"></i><i class="z-bad"></i><span class="scale-dot" style="left:${at(r.fair_price)}"></span><span class="scale-dot scale-dot-ask" style="left:${at(r.asking_price)}"></span></div>
        <span class="scale-mark scale-ask" style="left:${at(r.asking_price)}">Prix demandé <b>${fmtMAD(r.asking_price)}</b></span>
        <div class="scale-ends"><span>${fmtMAD(r.low)}</span><span>${fmtMAD(r.high)}</span></div>
      </div>`;
    zone(selected);
    card.setAttribute("aria-busy", "false");

    // the glow under the car takes the colour of this real verdict
    liveVerdict = key;
    scene.setVerdict(baseVerdict());
    scene.pulse();
  } catch (err) {
    // server down or error: hide the card quietly, the page stays usable
    console.warn("Exemple indisponible :", err.message);
    card.hidden = true;
  }
}

/* ---------- 4. Stats strip ---------- */
async function loadStats() {
  try {
    const a = await api("/api/about");
    const xgb = (a.price_models || []).find((m) => m.model === "XGBoost");

    /** Replace the text of an element by a count-up number. */
    const setCount = (id, value, { prefix = "", suffix = "", decimals = 0 } = {}) => {
      const el = document.getElementById(id);
      if (!el || value == null || Number.isNaN(Number(value))) return;   // keep the HTML fallback
      el.innerHTML = `${escapeHtml(prefix)}<span data-count-to="${Number(value)}" data-suffix="${escapeHtml(suffix)}" data-decimals="${decimals}">0${escapeHtml(suffix)}</span>`;
    };

    setCount("stat-rows", a.dataset?.clean_rows);
    setCount("stat-brands", a.dataset?.brands);
    if (xgb) setCount("stat-error", Math.round(xgb.median_error_pct), { prefix: "≈ ", suffix: " %" });
    // the demanding test: realistic messages never used for training (the same number as on the "Données & modèles" page)
    const acc = a.intent?.heldout_v2_accuracy ?? a.intent?.manual_accuracy;
    if (acc != null) setCount("stat-intent", Math.round(acc * 100), { suffix: " %" });

    setupReveal(document.getElementById("stats"));   // start the count-up when visible
  } catch (err) {
    console.warn("Statistiques indisponibles :", err.message);   // HTML fallback numbers stay
  }
}

/* ---------- 5. Sliding cards: the arrows move by one card ---------- */
function setupCards() {
  const track = document.getElementById("asks"), prev = document.getElementById("asks-prev"), next = document.getElementById("asks-next");
  const move = (dir) => track.scrollBy({ left: dir * (track.children[1].offsetLeft - track.children[0].offsetLeft), behavior: motion.reduced ? "auto" : "smooth" });
  prev.addEventListener("click", () => move(-1));
  next.addEventListener("click", () => move(1));
  const paint = () => {
    prev.disabled = track.scrollLeft < 8;
    next.disabled = track.scrollLeft > track.scrollWidth - track.clientWidth - 8;
  };
  track.addEventListener("scroll", paint, { passive: true });
  new ResizeObserver(paint).observe(track);
}

/* ---------- Boot ---------- */
hydrateIcons(document);   // safe to call again (common.js already did it once)
startScene();
loadExample();
loadStats();
setupCards();
