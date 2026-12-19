/* ==========================================================================
   page-verifier.js — the "Vérifier une annonce" page

   1. Load the catalog (brands, models, cities) from /api/catalog and fill the selects.
   2. Validate the form in the browser (French messages next to each field).
   3. Send the listing to POST /api/evaluate.
   4. Show the result: decision, verdict, price gauge, reasons, warnings…
   5. Extra: quick example chips, and prefill from the URL (?brand=…&model=…&year=…&km=…&price=…).
   ========================================================================== */
import { api, icon, fmtMAD, fmtInt, escapeHtml, motion } from "/static/js/common.js";
import { createCarScene } from "/static/js/car3d.js";

/* ---------- DOM shortcuts ---------- */
const $ = (sel) => document.querySelector(sel);
const form = $("#vf-form");
const brandSel = $("#f-brand");
const modelSel = $("#f-model");
const yearSel = $("#f-year");
const kmInput = $("#f-km");
const citySel = $("#f-city");
const priceInput = $("#f-price");
const submitBtn = $("#vf-submit");
const resetBtn = $("#vf-reset");
const resultCard = $("#vf-result");
const output = $("#vf-output");

const EMPTY_HTML = output.innerHTML;   // keep the empty state to show it again after "Réinitialiser"
const SUBMIT_HTML = submitBtn.innerHTML;

/* ---------- Constants ---------- */
const YEAR_MIN = 1980, YEAR_MAX = 2025;

// Example listings for the chips (model names = exact names from /api/catalog)
const EXAMPLES = [
  { brand: "Dacia", model: "Logan", year: 2018, km: 120000, price: 95000, fuel: "Diesel", gearbox: "Manual" },
  { brand: "Volkswagen", model: "GOLF 7", year: 2016, km: 180000, price: 150000, fuel: "Diesel", gearbox: "Manual" },
  { brand: "Peugeot", model: "208", year: 2019, km: 90000, price: 185000, fuel: "Diesel", gearbox: "Manual" },
];

// English values (sent to the API) -> French words (shown to the user)
const FUEL_FR = { Diesel: "Diesel", Petrol: "Essence", Hybrid: "Hybride", Electric: "Électrique", LPG: "GPL" };
const GEARBOX_FR = { Manual: "Manuelle", Automatic: "Automatique" };

// How each API answer is displayed: always an icon + a text (never colour alone)
const DECISION_UI = {
  "Acheter": { tone: "good", icon: "check-circle" },
  "Négocier": { tone: "warn", icon: "handshake" },
  "Ne pas acheter": { tone: "bad", icon: "ban" },
};
const VERDICT_UI = {
  "Bonne affaire": { tone: "good", icon: "thumbs-up", scene: "good" },
  "Prix correct": { tone: "fair", icon: "check", scene: "fair" },
  "Trop cher": { tone: "bad", icon: "alert", scene: "bad" },
};

let catalog = null;   // filled by loadCatalog()
let car3d = null;     // the compact 3D car
let busy = false;     // true while waiting for the API
let lastBody = null;  // the last request sent (to know which fields the user left empty)

/* ==========================================================================
   1. 3D car (compact turntable)
   ========================================================================== */
function initCar() {
  try {
    car3d = createCarScene(document.getElementById("vf-car"), { variant: "compact" });
  } catch (err) {
    // No WebGL or an error in three.js: the page still works without the 3D car
    console.warn("3D désactivée :", err);
    car3d = null;
  }
}

/* ==========================================================================
   2. Fill the selects
   ========================================================================== */
function fillYears() {
  // newest first: most used cars on the market are recent
  let html = '<option value="">Choisir…</option>';
  for (let y = YEAR_MAX; y >= YEAR_MIN; y--) html += `<option value="${y}">${y}</option>`;
  yearSel.innerHTML = html;
}

async function loadCatalog() {
  try {
    catalog = await api("/api/catalog");
  } catch (err) {
    brandSel.innerHTML = '<option value="">Indisponible</option>';
    showError(`Impossible de charger la liste des marques. ${err.message}`);
    return false;
  }
  // brands sorted alphabetically by their label (French collation: é, è… handled correctly)
  const brands = [...catalog.brands].sort((a, b) => a.label.localeCompare(b.label, "fr"));
  brandSel.innerHTML = '<option value="">Choisir une marque…</option>' +
    brands.map((b) => `<option value="${escapeHtml(b.name)}">${escapeHtml(b.label)}</option>`).join("");

  citySel.innerHTML = '<option value="">Non précisée</option>' +
    [...catalog.cities].sort((a, b) => a.localeCompare(b, "fr"))
      .map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
  return true;
}

/** Fill the "Modèle" select for the chosen brand (most popular models first). */
function fillModels(brandName) {
  const brand = catalog?.brands.find((b) => b.name === brandName);
  if (!brand) {
    modelSel.innerHTML = '<option value="">Choisissez d\'abord la marque</option>';
    modelSel.disabled = true;
    return;
  }
  const models = [...brand.models].sort((a, b) => b.count - a.count);
  modelSel.innerHTML = '<option value="">Choisir un modèle…</option>' +
    models.map((m) => `<option value="${escapeHtml(m.name)}">${escapeHtml(m.label)} (${fmtInt(m.count)} annonces)</option>`).join("");
  modelSel.disabled = false;
}

brandSel.addEventListener("change", () => {
  fillModels(brandSel.value);
  clearFieldError(brandSel);
  clearFieldError(modelSel);
});
[modelSel, yearSel].forEach((el) => el.addEventListener("change", () => clearFieldError(el)));
[kmInput, priceInput].forEach((el) => el.addEventListener("input", () => clearFieldError(el)));

/* ==========================================================================
   3. Validation (inline errors with aria-invalid + aria-describedby)
   ========================================================================== */
function setFieldError(el, message) {
  const err = document.getElementById("e-" + el.id.replace("f-", ""));
  el.setAttribute("aria-invalid", "true");
  if (err) err.textContent = message;
}
function clearFieldError(el) {
  const err = document.getElementById("e-" + el.id.replace("f-", ""));
  el.removeAttribute("aria-invalid");
  if (err) err.textContent = "";
}

/** Check every field. Returns the request body, or null if something is wrong. */
function validate() {
  let firstBad = null;
  const fail = (el, msg) => { setFieldError(el, msg); firstBad = firstBad || el; };
  [brandSel, modelSel, yearSel, kmInput, priceInput].forEach(clearFieldError);

  if (!brandSel.value) fail(brandSel, "Choisissez la marque.");
  if (!modelSel.value) fail(modelSel, brandSel.value ? "Choisissez le modèle." : "Choisissez d'abord la marque, puis le modèle.");

  const year = parseInt(yearSel.value, 10);
  if (!year) fail(yearSel, "Choisissez l'année.");

  // kilométrage is optional, but if given it must be a sensible number
  let km = null;
  if (kmInput.value.trim() !== "") {
    km = Number(kmInput.value);
    if (!Number.isFinite(km) || km < 0) fail(kmInput, "Entrez un kilométrage positif (ex. 120000).");
    else if (km > 1_000_000) fail(kmInput, "Kilométrage trop élevé (maximum 1 000 000 km).");
  } else if (kmInput.validity.badInput) {
    fail(kmInput, "Entrez uniquement des chiffres.");
  }

  const price = Number(priceInput.value);
  if (priceInput.value.trim() === "") fail(priceInput, "Entrez le prix demandé par le vendeur.");
  else if (!Number.isFinite(price) || price <= 1000) fail(priceInput, "Le prix doit être supérieur à 1 000 DH.");
  else if (price >= 10_000_000) fail(priceInput, "Le prix doit être inférieur à 10 000 000 DH.");

  if (firstBad) { firstBad.focus(); return null; }

  const body = {
    brand: brandSel.value,
    model: modelSel.value,
    year,
    fuel: form.elements.fuel.value,
    gearbox: form.elements.gearbox.value,
    asking_price: price,
  };
  if (km !== null) body.mileage_km = Math.round(km);
  if (citySel.value) body.city = citySel.value;
  return body;
}

/* ==========================================================================
   4. Submit -> API -> render
   ========================================================================== */
function setLoading(on) {
  busy = on;
  submitBtn.disabled = on;
  submitBtn.setAttribute("aria-busy", String(on));
  submitBtn.innerHTML = on
    ? '<span class="spinner" aria-hidden="true"></span><span>Analyse en cours…</span>'
    : SUBMIT_HTML;
  resultCard.setAttribute("aria-busy", String(on));
  if (on) {
    output.innerHTML = `
      <div class="vf-loading">
        <span class="sr-only">Analyse en cours…</span>
        <div class="skeleton" style="height:32px;width:65%"></div>
        <div class="skeleton" style="height:20px;width:40%"></div>
        <div class="skeleton" style="height:96px"></div>
        <div class="skeleton" style="height:16px;width:90%"></div>
        <div class="skeleton" style="height:16px;width:75%"></div>
      </div>`;
  }
}

async function analyse() {
  if (busy) return;
  const body = validate();
  if (!body) return;
  lastBody = body;
  setLoading(true);
  scrollToResult();
  try {
    const data = await api("/api/evaluate", { method: "POST", body });
    setLoading(false);
    renderResult(data);
  } catch (err) {
    setLoading(false);
    showError(err.message);
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();   // stay on the page: we call the API with fetch
  analyse();
});

/** On mobile the result is below the form: bring it into view. */
function scrollToResult() {
  if (window.matchMedia("(min-width: 1000px)").matches) return;   // desktop: result is beside the form
  resultCard.scrollIntoView({ behavior: motion.reduced ? "auto" : "smooth", block: "start" });
}

function showError(message) {
  output.innerHTML = `
    <div class="vf-error" role="alert">
      ${icon("x-circle", "icon icon-lg")}
      <div>
        <h3>L'analyse n'a pas pu aboutir</h3>
        <p>${escapeHtml(message)}</p>
        <p class="muted">Vos informations sont conservées : corrigez-les puis relancez l'analyse.</p>
      </div>
    </div>`;
  car3d?.setVerdict("neutral");
}

/* ---------- The price gauge ---------- */
/**
 * Horizontal bar: [ cheaper zone | normal range low–high | expensive zone ]
 * with a marker for the fair price and a bubble for the asking price.
 * The scale goes a bit beyond low/high; if the asking price is very far, we clamp it
 * to the edge and show an arrow ("hors échelle").
 */
function gaugeHTML(d) {
  const { low, high, fair_price: fair, asking_price: ask } = d;
  const span = Math.max(high - low, fair * 0.1);
  let min = low - span * 0.75;
  let max = high + span * 0.75;
  // extend the scale a little to include the asking price if it is not too far away
  if (ask < min && ask >= low - span * 2) min = ask - span * 0.15;
  if (ask > max && ask <= high + span * 2) max = ask + span * 0.15;
  min = Math.max(0, min);

  const pos = (v) => ((v - min) / (max - min)) * 100;
  const clamp = (p) => Math.min(98, Math.max(2, p));
  const askRaw = pos(ask);
  const askPos = clamp(askRaw);
  const out = askRaw < 2 ? "left" : askRaw > 98 ? "right" : "";
  const lowPos = pos(low), highPos = pos(high), fairPos = clamp(pos(fair));
  const tone = VERDICT_UI[d.verdict]?.tone || "fair";

  const arrow = out === "left" ? "◀ " : "";
  const arrowR = out === "right" ? " ▶" : "";
  const text = `Prix demandé ${fmtMAD(ask)}, prix juste ${fmtMAD(fair)}. ` +
    `80 % des annonces comparables sont entre ${fmtMAD(low)} et ${fmtMAD(high)}. ` +
    (ask < low ? "Le prix demandé est en dessous de cette fourchette."
      : ask > high ? "Le prix demandé est au-dessus de cette fourchette."
      : "Le prix demandé est dans cette fourchette.");

  // CSS custom properties carry the positions (in %); "--p" is used for the label shift trick
  return `
    <figure class="vf-gauge" data-tone="${tone}">
      <figcaption class="vf-gauge-title">Où se situe le prix&nbsp;?</figcaption>
      <p class="sr-only">${escapeHtml(text)}</p>
      <div class="vf-gauge-visual" aria-hidden="true">
        <div class="vf-gauge-ask ${out ? "is-out" : ""}" style="--p:${askPos}" data-start="${fairPos}">
          <span class="vf-gauge-bubble">${arrow}Demandé · <b>${fmtMAD(ask)}</b>${arrowR}${out ? '<small> (hors échelle)</small>' : ""}</span>
          <span class="vf-gauge-pin"></span>
        </div>
        <div class="vf-gauge-track">
          <span class="vf-zone vf-zone-low" style="width:${lowPos}%"></span>
          <span class="vf-zone vf-zone-mid" style="left:${lowPos}%;width:${highPos - lowPos}%"></span>
          <span class="vf-zone vf-zone-high" style="left:${highPos}%"></span>
          <span class="vf-gauge-fair" style="left:${fairPos}%"></span>
        </div>
        <div class="vf-gauge-fairlabel" style="--p:${fairPos}">
          <span>Prix juste · <b>${fmtMAD(fair)}</b></span>
        </div>
      </div>
      <ul class="vf-gauge-legend">
        <li><span class="vf-swatch vf-zone-low"></span>Moins cher que la normale <span class="muted">(&lt; ${fmtMAD(low)})</span></li>
        <li><span class="vf-swatch vf-zone-mid"></span>Fourchette normale, 80 % des annonces <span class="muted">(${fmtMAD(low)} – ${fmtMAD(high)})</span></li>
        <li><span class="vf-swatch vf-zone-high"></span>Plus cher que la normale <span class="muted">(&gt; ${fmtMAD(high)})</span></li>
      </ul>
    </figure>`;
}

/* ---------- The whole result ---------- */
function renderResult(d) {
  const dec = DECISION_UI[d.decision] || { tone: "fair", icon: "info" };
  const ver = VERDICT_UI[d.verdict] || { tone: "neutral", icon: "info", scene: "neutral" };
  const sign = d.diff_pct > 0 ? "+" : d.diff_pct < 0 ? "−" : "±";
  const diff = `${sign}${Math.abs(Math.round(d.diff_pct))} %`;
  const u = d.car_used || {};
  // nice names from the drop-down lists ("Golf 7" instead of the raw "GOLF 7"), without "(700 annonces)"
  const label = (sel, raw) => (sel.selectedOptions[0]?.value === raw ? sel.selectedOptions[0].textContent : raw || "")
    .replace(/\s*\(.*\)\s*$/, "");
  const title = `${label(brandSel, u.brand)} ${label(modelSel, u.model)} ${u.year || ""}`.trim();

  const list = (items, cls, ico) => items.map((t) => `<li class="${cls}">${icon(ico)}<span>${escapeHtml(t)}</span></li>`).join("");

  // what the model assumed (useful when fields were left empty)
  const kmText = u.mileage_km != null
    ? `${fmtInt(u.mileage_km)} km${(u.mileage_imputed || (lastBody && lastBody.mileage_km == null)) ? " (estimé selon l'âge)" : ""}`
    : "inconnu";
  const hyp = [
    `kilométrage ${kmText}`,
    `carburant ${FUEL_FR[u.fuel] || u.fuel || "—"}`,
    `boîte ${GEARBOX_FR[u.gearbox] || u.gearbox || "—"}`,
    u.city ? `ville ${u.city}${citySel.value ? "" : " (par défaut)"}` : "",
  ].filter(Boolean).join(" · ");

  // link to the chat with a ready-made question
  const q = `La ${title} avec ${u.mileage_km != null ? fmtInt(u.mileage_km) + " km" : "kilométrage inconnu"} à ${fmtInt(d.asking_price)} DH, c'est une bonne affaire ?`;

  output.innerHTML = `
    <div class="vf-res">
      <p class="vf-car-title">${escapeHtml(title)} · ${fmtMAD(d.asking_price)}</p>

      <div class="vf-decision vf-tone-${dec.tone}">
        ${icon(dec.icon, "icon vf-decision-icon")}
        <div>
          <span class="vf-decision-kicker">Recommandation</span>
          <strong class="vf-decision-text">${escapeHtml(d.decision)}</strong>
        </div>
      </div>

      <div class="vf-verdict-row">
        <span class="badge badge-${ver.tone}">${icon(ver.icon, "icon vf-badge-icon")} ${escapeHtml(d.verdict)}</span>
        <span class="vf-diff">écart : <b>${diff}</b> <span class="muted">vs prix juste</span></span>
      </div>

      <dl class="vf-kpis">
        <div><dt>Prix juste estimé</dt><dd>${fmtMAD(d.fair_price)}</dd></div>
        <div><dt>Prix demandé</dt><dd>${fmtMAD(d.asking_price)}</dd></div>
      </dl>

      ${gaugeHTML(d)}

      ${d.reasons?.length ? `
        <section class="vf-block">
          <h3>Pourquoi ?</h3>
          <ul class="vf-list">${list(d.reasons, "vf-reason", "check")}</ul>
        </section>` : ""}

      ${d.warnings?.length ? `
        <section class="vf-block vf-warnings">
          <h3>${icon("alert")} Points d'attention</h3>
          <ul class="vf-list">${list(d.warnings, "vf-warning", "alert")}</ul>
        </section>` : ""}

      <p class="vf-reliability">
        ${icon("database")}
        <span>Fiabilité : <b class="vf-rel-${escapeHtml(d.reliability)}">${escapeHtml(d.reliability)}</b> · ${fmtInt(d.n_similar_listings)} annonces de ce modèle</span>
      </p>
      <p class="muted vf-hyp">Hypothèses utilisées : ${escapeHtml(hyp)}.</p>

      <div class="disclaimer">
        ${icon("info")}
        <span>Ceci est un conseil indicatif basé sur les annonces marocaines de 2024, pas une garantie. Faites toujours inspecter la voiture par un mécanicien et vérifiez les papiers (carte grise, vignette, assurance, visite technique).</span>
      </div>

      <a class="btn btn-ghost vf-chat-link" href="/chat?q=${encodeURIComponent(q)}">
        ${icon("message")} Discuter de cette voiture avec le conseiller ${icon("arrow-right")}
      </a>
    </div>`;

  // slide the asking-price marker from the fair price to its real place (CSS transition)
  const askEl = output.querySelector(".vf-gauge-ask");
  if (askEl && !motion.reduced) {
    const target = askEl.style.getPropertyValue("--p");
    askEl.style.setProperty("--p", askEl.dataset.start);
    requestAnimationFrame(() => requestAnimationFrame(() => askEl.style.setProperty("--p", target)));
  }

  // 3D car: glow colour = verdict, plus a pulse ring
  car3d?.setVerdict(ver.scene);
  car3d?.pulse();
}

/* ==========================================================================
   5. Examples, reset, URL prefill
   ========================================================================== */
/** Put values in the form (brand first, because it fills the model list). */
function fillForm({ brand, model, year, km, price, fuel, gearbox, city }) {
  [brandSel, modelSel, yearSel, kmInput, priceInput].forEach(clearFieldError);
  if (brand) {
    // accept any case in the URL: "dacia" -> "Dacia"
    const b = catalog?.brands.find((x) => x.name.toLowerCase() === String(brand).toLowerCase());
    brandSel.value = b ? b.name : "";
    fillModels(brandSel.value);
  }
  if (model && !modelSel.disabled) {
    const opt = [...modelSel.options].find((o) => o.value.toLowerCase() === String(model).toLowerCase());
    modelSel.value = opt ? opt.value : "";
  }
  if (year) yearSel.value = [...yearSel.options].some((o) => o.value === String(year)) ? String(year) : "";
  if (km !== undefined) kmInput.value = km ?? "";
  if (price !== undefined) priceInput.value = price ?? "";
  if (fuel) { const r = form.querySelector(`input[name="fuel"][value="${CSS.escape(fuel)}"]`); if (r) r.checked = true; }
  if (gearbox) { const r = form.querySelector(`input[name="gearbox"][value="${CSS.escape(gearbox)}"]`); if (r) r.checked = true; }
  if (city !== undefined) citySel.value = [...citySel.options].some((o) => o.value === city) ? city : "";
}

// Quick examples: fill the form and analyse right away
document.querySelectorAll(".vf-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    if (!catalog) return;
    fillForm({ ...EXAMPLES[Number(chip.dataset.example)], city: "" });
    analyse();
  });
});

resetBtn.addEventListener("click", () => {
  form.reset();                 // radios go back to Diesel / Manuelle (their "checked" attribute)
  fillModels("");
  [brandSel, modelSel, yearSel, kmInput, priceInput].forEach(clearFieldError);
  output.innerHTML = EMPTY_HTML;
  car3d?.setVerdict("neutral");
  brandSel.focus();
});

/** ?brand=Dacia&model=Logan&year=2018&km=120000&price=95000&fuel=Diesel&gearbox=Manual */
function prefillFromURL() {
  const q = new URLSearchParams(location.search);
  if (![...q.keys()].length) return;
  const get = (k) => q.get(k) || undefined;
  fillForm({
    brand: get("brand"), model: get("model"), year: get("year"),
    km: get("km"), price: get("price"), fuel: get("fuel"), gearbox: get("gearbox"), city: get("city"),
  });
  // auto-analyse only if all the required fields are filled and valid
  if (brandSel.value && modelSel.value && yearSel.value && Number(priceInput.value) > 1000) analyse();
}

/* ---------- Start ---------- */
fillYears();
initCar();
loadCatalog().then((ok) => { if (ok) prefillFromURL(); });
