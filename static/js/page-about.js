/* ==========================================================================
   Moroccan Used Cars AI — "Données & modèles" page
   1. Loads everything from GET /api/about (one request).
   2. Renders: dataset stats, cleaning funnel, model table + MAE bars,
      chatbot metrics, figure gallery.
   3. Lightbox (<dialog>) for the figures, active link in the table of
      contents, and the "copy citation" button.
   ========================================================================== */
import { api, icon, fmtMAD, fmtInt, escapeHtml, setupReveal } from "/static/js/common.js";

const $ = (sel) => document.querySelector(sel);

/* ---------- Small French number helpers ---------- */
// 0.827 -> "0,827"
const fmtDec = (x, d = 3) => Number(x).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
// 0.878 -> "87,8 %"
const fmtPct = (ratio, d = 1) => `${fmtDec(ratio * 100, d)} %`;

/* French names for the cleaning steps (keys = names sent by the API) */
const STEP_FR = {
  "Raw data": "Données brutes",
  "Drop exact duplicates": "Suppression des doublons",
  "Drop rows without price": "Annonces sans prix",
  "Drop broken rows (bad fuel / missing brand)": "Lignes corrompues",
  "Drop 'For Parts' and 'Damaged' cars": "Véhicules pour pièces / accidentés",
  "Keep prices 10k - 3M MAD": "Prix hors 10 000 – 3 000 000 DH",
  "Remove price outliers per model": "Valeurs aberrantes par modèle (prix saisis en centimes…)",
};

/** Build one stat card. `countTo` makes the number animate (count-up) when visible. */
function statCard({ icon: ic, countTo, decimals = 0, suffix = "", label, sub = "" }) {
  return `
    <div class="card stat-card reveal">
      <span class="stat-icon">${icon(ic)}</span>
      <div class="stat">
        <span class="stat-value" data-count-to="${countTo}" data-decimals="${decimals}" data-suffix="${escapeHtml(suffix)}">0${escapeHtml(suffix)}</span>
        <span class="stat-label">${label}</span>
        ${sub ? `<span class="stat-sub muted">${sub}</span>` : ""}
      </div>
    </div>`;
}

/* ---------- 2. Dataset ---------- */
function renderDataset(ds) {
  $("#ds-name").textContent = ds.name;
  $("#ds-source").innerHTML = `${escapeHtml(ds.source)} — <a href="${escapeHtml(ds.url)}" rel="noopener">page du jeu de données</a>`;
  $("#ds-license").innerHTML = `<span class="badge badge-neutral">${escapeHtml(ds.license)}</span>`;
  const doi = $("#ds-doi");
  doi.textContent = ds.doi;
  doi.href = `https://doi.org/${ds.doi}`;
  $("#dataset-card").removeAttribute("aria-busy");

  const kept = ds.clean_rows / ds.raw_rows;
  $("#ds-stats").innerHTML = `
    <div class="card stat-card stat-wide reveal">
      <span class="stat-icon">${icon("database")}</span>
      <div class="stat">
        <span class="stat-value">
          <span data-count-to="${ds.raw_rows}">0</span>
          <span class="stat-arrow" aria-label="devient">→</span>
          <span class="text-amber" data-count-to="${ds.clean_rows}">0</span>
        </span>
        <span class="stat-label">annonces brutes → annonces propres (${fmtPct(kept, 0)} conservées)</span>
      </div>
    </div>
    ${statCard({ icon: "car", countTo: ds.brands, label: "marques" })}
    ${statCard({ icon: "layers", countTo: ds.models, label: "modèles" })}
    ${statCard({ icon: "map-pin", countTo: ds.cities, label: "villes" })}
    ${statCard({ icon: "wallet", countTo: ds.median_price, suffix: " DH", label: "prix médian" })}`;
  $("#arch-rows").textContent = fmtInt(ds.clean_rows);
}

/* ---------- 3. Cleaning funnel ---------- */
function renderCleaning(steps) {
  const raw = steps[0]?.rows || 1;
  const list = $("#funnel");
  list.innerHTML = steps.map((s, i) => {
    const pct = (s.rows / raw) * 100;
    const name = STEP_FR[s.step] || s.step;
    return `
      <li class="funnel-step reveal" style="--d:${i * 70}ms">
        <div class="funnel-head">
          <span class="funnel-idx">${i + 1}</span>
          <span class="funnel-name">${escapeHtml(name)}</span>
          <span class="funnel-rows"><strong>${fmtInt(s.rows)}</strong> annonces</span>
        </div>
        <div class="funnel-track" aria-hidden="true"><span class="funnel-bar" style="--w:${pct.toFixed(2)}%"></span></div>
        <span class="funnel-removed ${s.removed ? "" : "is-zero"}">
          ${s.removed ? `− ${fmtInt(s.removed)} retirées` : "point de départ"}
        </span>
      </li>`;
  }).join("");
  list.removeAttribute("aria-busy");
}

/* ---------- 4. Price models ---------- */
function renderModels(models, best, cvMae, coverage) {
  // table rows
  $("#models-body").innerHTML = models.map((m) => {
    const isBest = m.model === best;
    return `
      <tr class="${isBest ? "is-best" : ""}">
        <th scope="row">
          <span class="model-name">${escapeHtml(m.model)}</span>
          ${isBest ? `<span class="badge badge-warn">${icon("sparkles")} Meilleur modèle</span>` : ""}
        </th>
        <td>${fmtInt(m.mae)}</td>
        <td>${fmtInt(m.rmse)}</td>
        <td>${fmtDec(m.r2)}</td>
        <td>${fmtDec(m.r2_log)}</td>
        <td>${fmtDec(m.median_error_pct, 1)} %</td>
      </tr>`;
  }).join("");

  // horizontal MAE bars: width relative to the largest MAE
  const maxMae = Math.max(...models.map((m) => m.mae));
  const sorted = [...models].sort((a, b) => a.mae - b.mae);
  $("#mae-bars").innerHTML = `<ul class="bar-list">${sorted.map((m, i) => {
    const isBest = m.model === best;
    return `
      <li class="bar-item ${isBest ? "is-best" : ""}">
        <span class="bar-name">${escapeHtml(m.model)}${isBest ? ` <span class="sr-only">(meilleur modèle)</span>` : ""}</span>
        <span class="bar-track"><span class="bar-fill" style="--w:${((m.mae / maxMae) * 100).toFixed(1)}%; --d:${i * 120}ms"></span></span>
        <span class="bar-value">${fmtMAD(m.mae)}${isBest ? ` ${icon("check", "icon icon-sm", "meilleur")}` : ""}</span>
      </li>`;
  }).join("")}</ul>`;
  // the card may already be visible (skeleton): reset it so the bars grow when setupReveal sees it again
  $(".mae-card").classList.remove("in");

  $("#cv-mae").textContent = fmtMAD(cvMae);
  $("#coverage").textContent = fmtPct(coverage, 0);
}

/* ---------- 5. Chatbot metrics ---------- */
function renderIntent(it) {
  const gain = (it.cv_accuracy - it.words_only_cv_accuracy) * 100;
  $("#intent-stats").innerHTML = `
    ${statCard({ icon: "message", countTo: it.n_sentences, label: "phrases d'entraînement", sub: "français + darija (intents.csv)" })}
    ${statCard({ icon: "layers", countTo: it.n_intents, label: "intentions", sub: "salutation, budget, annonce, prix…" })}
    ${statCard({ icon: "check-circle", countTo: it.split_accuracy * 100, decimals: 1, suffix: " %", label: "accuracy (test 80/20)" })}
    ${statCard({ icon: "refresh", countTo: it.cv_accuracy * 100, decimals: 1, suffix: " %", label: `validation croisée (± ${fmtDec(it.cv_std * 100, 1)} pts)` })}
    ${statCard({ icon: "sparkles", countTo: (it.heldout_v2_accuracy ?? it.manual_accuracy) * 100, decimals: 1, suffix: " %", label: "sur des messages nouveaux", sub: `${it.heldout_v2_n ?? ""} messages réalistes, jamais vus` })}
    <div class="card stat-card baseline reveal">
      <span class="stat-icon">${icon("chart")}</span>
      <div class="stat">
        <span class="stat-label">Base « mots seuls » vs mots + caractères (CV)</span>
        <div class="compare">
          <div class="compare-row"><span>Mots seuls</span><span class="compare-track"><span class="compare-fill" style="--w:${it.words_only_cv_accuracy * 100}%"></span></span><strong>${fmtPct(it.words_only_cv_accuracy)}</strong></div>
          <div class="compare-row is-best"><span>+ caractères</span><span class="compare-track"><span class="compare-fill" style="--w:${it.cv_accuracy * 100}%"></span></span><strong>${fmtPct(it.cv_accuracy)}</strong></div>
        </div>
        <span class="stat-sub muted">Gain : <strong>+${fmtDec(gain, 1)} pts</strong> grâce aux n-grammes de caractères (fautes, darija).</span>
      </div>
    </div>`;
}

/* ---------- 7. Gallery + lightbox ---------- */
let figures = [];
let current = 0;
let opener = null; // the card button that opened the lightbox (focus goes back to it)

function renderGallery(figs) {
  figures = figs;
  $("#gallery").innerHTML = figs.map((f, i) => `
    <li class="reveal" style="--d:${(i % 3) * 70}ms">
      <button class="fig-card card-hover" type="button" data-index="${i}" aria-label="Agrandir : ${escapeHtml(f.title)}">
        <span class="fig-surface">
          <img src="${escapeHtml(f.url)}" alt="${escapeHtml(f.title)}" loading="lazy" decoding="async" width="800" height="500">
        </span>
        <span class="fig-text">
          <span class="fig-title">${escapeHtml(f.title)}</span>
          <span class="fig-caption">${escapeHtml(f.caption)}</span>
        </span>
      </button>
    </li>`).join("");
}

function showFigure(i) {
  current = (i + figures.length) % figures.length; // wrap around
  const f = figures[current];
  const img = $("#lb-img");
  img.src = f.url;
  img.alt = f.title;
  $("#lb-title").textContent = f.title;
  $("#lb-caption").textContent = f.caption;
  $("#lb-count").textContent = `Figure ${current + 1} / ${figures.length}`;
}

function setupLightbox() {
  const dlg = $("#lightbox");
  if (typeof dlg.showModal !== "function") return; // very old browser: images stay in the page

  $("#gallery").addEventListener("click", (e) => {
    const btn = e.target.closest(".fig-card");
    if (!btn) return;
    opener = btn;
    showFigure(Number(btn.dataset.index));
    dlg.showModal();
    $("#lb-close").focus();
  });
  $("#lb-close").addEventListener("click", () => dlg.close());
  $("#lb-prev").addEventListener("click", () => showFigure(current - 1));
  $("#lb-next").addEventListener("click", () => showFigure(current + 1));
  dlg.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") { e.preventDefault(); showFigure(current - 1); }
    if (e.key === "ArrowRight") { e.preventDefault(); showFigure(current + 1); }
  });
  // click on the dark backdrop (outside the inner box) closes the dialog
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
  // Esc closes natively; in every case focus returns to the card that opened it
  dlg.addEventListener("close", () => {
    const target = $(`.fig-card[data-index="${current}"]`) || opener;
    target?.focus();
  });
}

/* ---------- Table of contents: highlight the section on screen ---------- */
function setupToc() {
  const links = [...document.querySelectorAll(".toc-list a")];
  const byId = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
  if (!("IntersectionObserver" in window)) return;
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      links.forEach((a) => a.removeAttribute("aria-current"));
      const a = byId.get(e.target.id);
      if (a) {
        a.setAttribute("aria-current", "true");
        // keep the active chip visible in the horizontal bar (mobile).
        // We scroll ONLY the chip bar sideways: scrollIntoView() would also scroll the whole page
        // back up to the bar (the bar is no longer sticky), which blocked scrolling down.
        const bar = a.closest(".toc-list");
        if (bar) bar.scrollTo({ left: a.offsetLeft - bar.clientWidth / 2 + a.offsetWidth / 2, behavior: "auto" });
      }
    }
  }, { rootMargin: "-40% 0px -55% 0px" });
  byId.forEach((_, id) => { const s = document.getElementById(id); if (s) io.observe(s); });
}

/* ---------- 10. Copy citation ---------- */
function setupCopy() {
  const btn = $("#copy-cite");
  const status = $("#cite-status");
  const text = $("#cite-text").textContent.trim();

  const done = (ok) => {
    status.textContent = ok ? "Citation copiée ✓" : "Copie impossible : le texte est sélectionné, faites Ctrl+C.";
    status.className = `cite-status ${ok ? "ok" : "warn"}`;
    setTimeout(() => { status.textContent = ""; }, 4000);
  };

  // Fallback for http pages / old browsers: hidden textarea + execCommand
  const legacyCopy = () => {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch { ok = false; }
    ta.remove();
    return ok;
  };
  // Last resort: select the citation so the user can copy it themselves
  const selectText = () => {
    const range = document.createRange();
    range.selectNodeContents($("#cite-text"));
    const sel = window.getSelection();
    sel.removeAllRanges(); sel.addRange(range);
  };

  btn.addEventListener("click", async () => {
    try {
      if (!navigator.clipboard) throw new Error("no clipboard API");
      await navigator.clipboard.writeText(text);
      done(true);
    } catch {
      const ok = legacyCopy();
      if (!ok) selectText();
      done(ok);
    }
  });
}

/* ---------- Error state ---------- */
function showError(msg) {
  const box = $("#about-error");
  box.hidden = false;
  box.innerHTML = `${icon("alert")} <span>Impossible de charger les données de la page : ${escapeHtml(msg)}</span>`;
  // replace every remaining skeleton by a short message
  document.querySelectorAll("#ds-stats, #funnel, #mae-bars, #intent-stats, #gallery").forEach((el) => {
    el.innerHTML = `<p class="muted">Données indisponibles.</p>`;
    el.removeAttribute("aria-busy");
  });
  $("#models-body").innerHTML = `<tr><td colspan="6" class="muted">Données indisponibles.</td></tr>`;
}

/* ---------- Boot ---------- */
setupToc();
setupCopy();
setupLightbox();

try {
  const data = await api("/api/about");
  renderDataset(data.dataset);
  renderCleaning(data.cleaning);
  renderModels(data.price_models, data.best_model, data.cv_mae, data.price_range_coverage);
  renderIntent(data.intent);
  renderGallery(data.figures);
  setupReveal(); // observe the new .reveal and [data-count-to] elements
} catch (err) {
  showError(err.message);
}
