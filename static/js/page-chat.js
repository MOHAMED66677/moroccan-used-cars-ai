/* ==========================================================================
   Chat page — talks to our own local chatbot (POST /api/chat).

   How it works:
     1. The user types a message (or clicks a suggestion chip).
     2. We show the user's bubble + a "typing" indicator, and call the API with our session_id
        (the server remembers the conversation for this id: brand, year, price...).
     3. We show the bot's reply (rendered SAFELY with renderMarkdown), a small "NLU" chip
        (which intention the classifier found + its confidence), and we update the sidebar
        ("Ce que j'ai compris" + the colour of the 3D car glow after an evaluation).
     4. Everything is saved in sessionStorage, so a page refresh continues the same conversation.

   Demo mode (for report screenshots): /chat?demo=1 starts a fresh conversation and sends two
   example messages automatically. The demo is never saved in sessionStorage.
   ========================================================================== */
import { api, renderMarkdown, escapeHtml, icon, hydrateIcons, fmtMAD, fmtInt, motion } from "/static/js/common.js";

/* ---------- Constants ---------- */
const STORE_KEY = "carAdvisor.chat.v1";
const MIN_TYPING_MS = 400;          // the typing dots stay at least this long (no flashing)
const MAX_SAVED_MESSAGES = 80;      // keep sessionStorage small

const SUGGESTIONS = [
  { text: "Combien vaut une Clio 4 2017 ?", icon: "gauge" },
  { text: "Golf 7 2016, 180 000 km à 150 000 DH, bon prix ?", icon: "check" },
  { text: "bghit tomobil l l3ayla b 12 mlyon", icon: "wallet" },
  { text: "Logan wla Sandero 2018 ?", icon: "layers" },
  { text: "chhal katn9ss Golf 7 f l3am ?", icon: "chart" },
  { text: "fin nchri Duster rkhissa ?", icon: "road" },
];

const DEMO_MESSAGES = [
  "l9it golf 7 2015 b 16 mlyon, 290 000 km, wach nchriha ?",
  "Qu'est-ce qui influence le prix ?",
];

const WELCOME = [
  "**Salam !** Je suis votre conseiller IA pour l'achat d'une voiture d'occasion au Maroc.",
  "",
  "Je peux :",
  "• **Estimer le prix juste** d'une voiture (marque, modèle, année, kilométrage)",
  "• **Vérifier une annonce** : bonne affaire, prix correct ou trop cher ?",
  "• **Proposer des voitures** pour votre budget et votre usage (famille, ville, 4x4…)",
  "• **Comparer deux voitures**, dire **combien elles perdent par an** et **où les acheter moins cher**",
  "",
  "Écrivez en français ou en **darija** (« bghit tomobil b 80 alf »). Tout tourne en local, sans API externe.",
].join("\n");

// Labels shown in the sidebar
const GOAL_LABELS = {
  predict_price: "Estimer un prix",
  evaluate_listing: "Évaluer une annonce",
  budget_search: "Recherche par budget",
  compare_cars: "Comparer deux voitures",
  depreciation: "Décote par an",
  best_city: "Meilleure ville",
};
const USAGE_FR = { famille: "Familiale", ville: "Citadine", economique: "Économique", suv: "SUV / 4x4",
                   luxe: "Haut de gamme", premiere: "Première voiture" };
const FUEL_FR = { Diesel: "Diesel", Petrol: "Essence", Hybrid: "Hybride", Electric: "Électrique", LPG: "GPL" };
const GEARBOX_FR = { Manual: "Manuelle", Automatic: "Automatique" };
// API verdict text -> 3D glow colour + badge style + icon
const VERDICTS = {
  "Bonne affaire": { kind: "good", icon: "check-circle" },
  "Prix correct": { kind: "fair", icon: "info" },
  "Trop cher": { kind: "bad", icon: "x-circle" },
};

/* ---------- DOM references ---------- */
const $ = (id) => document.getElementById(id);
const log = $("chat-log");
const scroller = $("chat-scroll");
const form = $("chat-form");
const input = $("chat-input");
const sendBtn = $("send-btn");
const charCount = $("char-count");
const nluToggle = $("nlu-toggle");
const resetBtn = $("reset-btn");
const jumpBtn = $("jump-btn");
const strip = $("suggest-strip");
const stripChips = $("strip-chips");
const side = $("chat-side");
const backdrop = $("side-backdrop");
const detailsBtn = $("details-btn");
const sideClose = $("side-close");
const slotsEl = $("slots");
const goalEl = $("goal-label");
const verdictLine = $("verdict-line");

/* ---------- State ---------- */
const isDemo = new URLSearchParams(location.search).get("demo") === "1";
const persist = !isDemo;            // demo conversations are never saved

function emptyState() {
  return { sessionId: null, messages: [], nlu: true, side: { slots: {}, goal: null, verdict: null } };
}
let state = loadState();
let busy = false;                   // true while we wait for the server
let generation = 0;                 // increases on "Nouvelle conversation": late answers from the old chat are ignored

function loadState() {
  if (!persist) return emptyState();
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE_KEY));
    return saved && Array.isArray(saved.messages) ? { ...emptyState(), ...saved } : emptyState();
  } catch {
    return emptyState();
  }
}
function saveState() {
  if (!persist) return;
  state.messages = state.messages.slice(-MAX_SAVED_MESSAGES);
  try { sessionStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch { /* storage full or blocked: ignore */ }
}

/* ==========================================================================
   Scrolling: follow new messages, but don't yank the view if the user scrolled up
   ========================================================================== */
function nearBottom() {
  return scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 80;
}
function scrollToBottom(smooth = true) {
  scroller.scrollTo({ top: scroller.scrollHeight, behavior: smooth && !motion.reduced ? "smooth" : "auto" });
}
/** Run `addFn` (which adds something to the log) and then scroll if the user was at the bottom. */
function withAutoScroll(addFn, force = false) {
  const stick = force || nearBottom();
  const result = addFn();
  if (stick) scrollToBottom();
  else jumpBtn.hidden = false;      // new content below: offer a "jump to latest" button
  return result;
}
scroller.addEventListener("scroll", () => { if (nearBottom()) jumpBtn.hidden = true; }, { passive: true });
jumpBtn.addEventListener("click", () => { scrollToBottom(); jumpBtn.hidden = true; input.focus(); });

/* ==========================================================================
   Rendering messages
   ========================================================================== */
function el(tag, cls, html) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (html !== undefined) node.innerHTML = html;
  return node;
}

/** Bot message: avatar + bubble (safe markdown) + optional NLU chip. */
function renderBot(msg, animate = true) {
  const row = el("div", `msg msg-bot${animate ? " enter" : ""}`);
  row.append(el("span", "msg-avatar", icon("bot")));
  const body = el("div", "msg-body");
  const bubble = el("div", "bubble rich", renderMarkdown(msg.text));   // renderMarkdown escapes HTML first
  body.append(bubble);
  if (msg.intent) {
    const pct = Math.round((msg.confidence || 0) * 100);
    const chip = el("span", "nlu-chip",
      `${icon("cpu")}<span>intention : <code>${escapeHtml(msg.intent)}</code> · ${pct} %</span>`);
    chip.title = "Résultat du classifieur d'intentions (TF-IDF + régression logistique)";
    body.append(chip);
  }
  // Emotion chip: what the emotional-intelligence module felt in the user's message
  if (msg.emotion) {
    const e = el("span", "nlu-chip",
      `${icon("heart")}<span>émotion : <code>${escapeHtml(msg.emotion.label)}</code></span>`);
    e.title = "Détecteur d'émotions (lexique français, darija et arabe) : le bot adapte son ton";
    body.append(e);
  }
  // Second chip when the local LLM (Atlas-Chat via Ollama) helped: understood and/or rewrote in Darija
  if (msg.llm && (msg.llm.understand || msg.llm.rewrite)) {
    const jobs = [msg.llm.understand && "compréhension", msg.llm.rewrite && "réponse en darija"].filter(Boolean).join(" + ");
    const secs = msg.llm.ms ? ` · ${Math.max(1, Math.round(msg.llm.ms / 1000))} s` : "";
    const chip = el("span", "nlu-chip nlu-chip-llm",
      `${icon("sparkles")}<span>LLM local Atlas-Chat : ${escapeHtml(jobs)}${secs}</span>`);
    chip.title = "Le modèle de langage local a aidé ; les prix viennent toujours du modèle XGBoost";
    body.append(chip);
  }
  row.append(body);
  log.append(row);
  return row;
}

/** User message: plain text only (textContent = never interpreted as HTML). */
function renderUser(text, animate = true) {
  const row = el("div", `msg msg-user${animate ? " enter" : ""}`);
  const body = el("div", "msg-body");
  const bubble = el("div", "bubble");
  bubble.textContent = text;
  body.append(bubble);
  row.append(body);
  log.append(row);
  return row;
}

/** Error bubble with a "Réessayer" button. */
function renderError(message, onRetry) {
  const row = el("div", "msg msg-bot msg-error enter");
  row.setAttribute("role", "alert");
  row.append(el("span", "msg-avatar", icon("alert")));
  const body = el("div", "msg-body");
  const bubble = el("div", "bubble");
  const p = el("p");
  p.textContent = `Oups, je n'ai pas pu répondre : ${message}`;
  const retry = el("button", "btn btn-sm", `${icon("refresh")}<span>Réessayer</span>`);
  retry.type = "button";
  retry.addEventListener("click", () => { row.remove(); onRetry(); });
  bubble.append(p, retry);
  body.append(bubble);
  row.append(body);
  log.append(row);
  return row;
}

/** Three animated dots while the bot "thinks". */
function renderTyping() {
  const row = el("div", "msg msg-bot typing enter");
  // with the local LLM on, an answer can take ~45 s: say so, so the user knows it is working
  if (document.getElementById("llm-toggle")?.checked) row.dataset.llm = "Atlas-Chat rédige en darija… (environ 45 s)";
  row.append(el("span", "msg-avatar", icon("bot")));
  const body = el("div", "msg-body");
  body.append(el("div", "bubble",
    '<span class="dot"></span><span class="dot"></span><span class="dot"></span><span class="sr-only">Le conseiller écrit…</span>'));
  row.append(body);
  log.append(row);
  return row;
}

/** Build suggestion chip buttons inside `container`. */
function fillChips(container) {
  container.innerHTML = "";
  for (const s of SUGGESTIONS) {
    const b = el("button", "chip", `${icon(s.icon)}<span></span>`);
    b.type = "button";
    b.querySelector("span").textContent = s.text;
    b.addEventListener("click", () => { send(s.text); });
    container.append(b);
  }
}

/** Welcome message (local, no API call) + suggestion chips under it while the chat is empty. */
function renderWelcome() {
  renderBot({ text: WELCOME }, false);
  if (!state.messages.some((m) => m.role === "user")) {
    const chips = el("div", "chips welcome-chips");
    chips.id = "welcome-chips";
    chips.setAttribute("role", "group");
    chips.setAttribute("aria-label", "Exemples de questions");
    fillChips(chips);
    log.append(chips);
    strip.hidden = true;
  } else {
    strip.hidden = false;
  }
}

/** After the first user message: the chips move from under the welcome message to above the input. */
function moveChipsToStrip() {
  $("welcome-chips")?.remove();
  strip.hidden = false;
}

function setBusy(on) {
  busy = on;
  log.setAttribute("aria-busy", String(on));
  document.querySelectorAll(".chip").forEach((c) => { c.disabled = on; });
  updateSendButton();
}

/* ==========================================================================
   Sending a message
   ========================================================================== */
/** Add the user's bubble and ask the server. Returns a promise that resolves when the answer is shown. */
async function send(rawText) {
  const text = String(rawText).trim().slice(0, 500);
  if (!text || busy) return;
  moveChipsToStrip();
  withAutoScroll(() => renderUser(text), true);   // always follow our own message
  state.messages.push({ role: "user", text });
  saveState();
  input.value = "";
  autoGrow();
  await ask(text);
}

/** Call the API (also used by the "Réessayer" button, without adding the user bubble again). */
async function ask(text) {
  const myGen = generation;
  setBusy(true);
  // The user just sent this message, so we always follow the answer. (Checking nearBottom() here
  // fails while the smooth scroll to the user's bubble is still running.)
  const typing = withAutoScroll(() => renderTyping(), true);
  const t0 = performance.now();
  try {
    const data = await api("/api/chat", { method: "POST",
      body: { message: text, session_id: state.sessionId, darija_llm: !!document.getElementById("llm-toggle")?.checked } });
    const wait = MIN_TYPING_MS - (performance.now() - t0);
    if (wait > 0) await new Promise((r) => setTimeout(r, wait));
    if (myGen !== generation) return;               // the user started a new conversation meanwhile
    typing.remove();
    state.sessionId = data.session_id;
    const msg = { role: "bot", text: data.reply, intent: data.intent, confidence: data.confidence, llm: data.llm,
                  emotion: data.emotion };
    withAutoScroll(() => renderBot(msg), true);
    state.messages.push(msg);
    updateSidebar(data);
    saveState();
  } catch (err) {
    if (myGen !== generation) return;
    typing.remove();
    withAutoScroll(() => renderError(err.message || "erreur inconnue", () => ask(text)), true);
  } finally {
    if (myGen === generation) setBusy(false);
    // keep the keyboard open on mobile / focus on desktop (not in demo: headless screenshots)
    if (!isDemo) input.focus({ preventScroll: true });
  }
}

/* ---------- Input: auto-grow, Enter to send, Shift+Enter for a new line ---------- */
function autoGrow() {
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight + 2}px`;   // CSS max-height stops it at ~5 lines
  charCount.textContent = String(input.value.length);
  updateSendButton();
}
function updateSendButton() {
  sendBtn.disabled = busy || !input.value.trim();
}
input.addEventListener("input", autoGrow);
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    if (!busy) send(input.value);
  }
});
form.addEventListener("submit", (e) => { e.preventDefault(); send(input.value); });

/* ---------- NLU chips toggle ---------- */
function applyNlu() {
  nluToggle.checked = state.nlu;
  log.classList.toggle("nlu-off", !state.nlu);
}
nluToggle.addEventListener("change", () => { state.nlu = nluToggle.checked; applyNlu(); saveState(); });

/* ---------- New conversation ---------- */
resetBtn.addEventListener("click", () => {
  generation += 1;                 // ignore any answer still on its way
  const nlu = state.nlu;
  state = emptyState();
  state.nlu = nlu;
  if (persist) sessionStorage.removeItem(STORE_KEY);
  saveState();
  log.innerHTML = "";
  jumpBtn.hidden = true;
  setBusy(false);
  renderWelcome();
  renderSidebar({}, null, null, false);
  car?.setVerdict("neutral");
  input.value = "";
  autoGrow();
  input.focus();
});

/* ==========================================================================
   Sidebar: "Ce que j'ai compris" + 3D car
   ========================================================================== */
const SLOT_ROWS = [
  { key: "brand", label: "Marque" },
  { key: "model", label: "Modèle" },
  { key: "year", label: "Année" },
  { key: "mileage_km", label: "Kilométrage", fmt: (v) => `${fmtInt(v)} km` },
  { key: "money", label: "Prix demandé" },              // price or budget, see moneyRow()
  { key: "fuel", label: "Carburant", fmt: (v) => FUEL_FR[v] || v },
  { key: "gearbox", label: "Boîte", fmt: (v) => GEARBOX_FR[v] || v },
  { key: "city", label: "Ville" },
  { key: "usage", label: "Usage", fmt: (v) => USAGE_FR[v] || v },
];
let shownValues = {};               // what the sidebar currently shows (to highlight changes)

/** Price for an evaluation, budget for a budget search. */
function moneyRow(slots, goal) {
  if (slots.budget != null && (goal === "budget_search" || slots.price == null)) return { label: "Budget", value: fmtMAD(slots.budget) };
  if (slots.price != null) return { label: "Prix demandé", value: fmtMAD(slots.price) };
  return { label: goal === "budget_search" ? "Budget" : "Prix demandé", value: null };
}

function renderSidebar(slots = {}, goal = null, verdict = null, highlight = true) {
  slotsEl.innerHTML = "";
  const next = {};
  for (const row of SLOT_ROWS) {
    let label = row.label, value = null;
    if (row.key === "money") ({ label, value } = moneyRow(slots, goal));
    else if (slots[row.key] != null && slots[row.key] !== "") value = row.fmt ? row.fmt(slots[row.key]) : String(slots[row.key]);
    const dt = el("dt");
    dt.textContent = label;
    const dd = el("dd", value ? "" : "unknown");
    dd.textContent = value || "—";
    if (highlight && value && shownValues[row.key] !== value && !motion.reduced) dd.classList.add("flash");
    next[row.key] = value;
    slotsEl.append(dt, dd);
  }
  shownValues = next;

  goalEl.textContent = GOAL_LABELS[goal] || "Aucune pour l'instant";
  goalEl.classList.toggle("empty", !GOAL_LABELS[goal]);

  const v = VERDICTS[verdict];
  verdictLine.innerHTML = v
    ? `<span class="badge badge-${v.kind}">${icon(v.icon)}<span></span></span>`
    : `<span class="badge badge-neutral">${icon("gauge")}<span>En attente d'une annonce</span></span>`;
  if (v) verdictLine.querySelector(".badge > span").textContent = `Dernier verdict : ${verdict}`;
}

/** Called after each API answer. */
function updateSidebar(data) {
  const verdict = data.result_type === "evaluation" && data.result?.verdict ? data.result.verdict : state.side.verdict;
  state.side = { slots: data.slots || {}, goal: data.goal || null, verdict };
  renderSidebar(state.side.slots, state.side.goal, verdict);
  if (data.result_type) {                         // a new result: update the glow + pulse ring
    if (data.result_type === "evaluation") car?.setVerdict(VERDICTS[verdict]?.kind || "neutral");
    car?.pulse();
  }
}

/* ---------- 3D car (loaded only when the sidebar is visible) ---------- */
let car = null;
let carLoading = false;
const desktopMQ = window.matchMedia("(min-width: 1000px)");

async function ensureCar() {
  if (car || carLoading) return;
  carLoading = true;
  try {
    const { createCarScene } = await import("/static/js/car3d.js");
    car = createCarScene($("car-stage"), { variant: "compact" });
    car.setVerdict(VERDICTS[state.side.verdict]?.kind || "neutral");
  } catch (e) {
    // no 3D (old browser / WebGL off): the chat still works, show the soft CSS fallback
    $("car-stage").classList.add("scene3d", "no-webgl");
  }
}

/* ---------- Mobile: sidebar as a bottom sheet ---------- */
function openSheet() {
  side.classList.add("open");
  backdrop.hidden = false;
  detailsBtn.setAttribute("aria-expanded", "true");
  ensureCar();
  sideClose.focus();
}
function closeSheet(returnFocus = true) {
  if (!side.classList.contains("open")) return;
  side.classList.remove("open");
  backdrop.hidden = true;
  detailsBtn.setAttribute("aria-expanded", "false");
  if (returnFocus) detailsBtn.focus();
}
detailsBtn.addEventListener("click", () => (side.classList.contains("open") ? closeSheet() : openSheet()));
sideClose.addEventListener("click", () => closeSheet());
backdrop.addEventListener("click", () => closeSheet());
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeSheet(); });
desktopMQ.addEventListener("change", (e) => { if (e.matches) { closeSheet(false); ensureCar(); } });

/* ==========================================================================
   Start
   ========================================================================== */
function restore() {
  renderWelcome();
  for (const m of state.messages) {
    if (m.role === "user") renderUser(m.text, false);
    else renderBot(m, false);
  }
  renderSidebar(state.side.slots, state.side.goal, state.side.verdict, false);
  scrollToBottom(false);
}

fillChips(stripChips);
hydrateIcons(document.querySelector(".chat-app"));
applyNlu();
restore();
autoGrow();
if (desktopMQ.matches) ensureCar();

if (isDemo) {
  // Demo for screenshots: send the example messages one after the other (each waits for its answer)
  (async () => {
    for (const m of DEMO_MESSAGES) await send(m);
  })();
} else if (!matchMedia("(pointer: coarse)").matches) {
  input.focus({ preventScroll: true });       // desktop: ready to type (no keyboard pop-up on phones)
}

/* ==========================================================================
   ?q=... (link from the "Vérifier une annonce" page): pre-fill the input box.
   We do not send it automatically: the user reads it and presses Enter.
   ========================================================================== */
const preset = new URLSearchParams(location.search).get("q");
if (preset && !isDemo) {
  input.value = preset.slice(0, 500);
  autoGrow();
  input.dispatchEvent(new Event("input"));   // updates the counter and the send button
  input.focus();
}


/* ==========================================================================
   Optional local LLM (Atlas-Chat via Ollama): the switch is enabled only if the server sees it.
   ========================================================================== */
const llmToggle = document.getElementById("llm-toggle");
const llmHint = document.getElementById("llm-hint");
llmToggle.checked = sessionStorage.getItem("carAdvisor.llm") === "1";
llmToggle.addEventListener("change", () => sessionStorage.setItem("carAdvisor.llm", llmToggle.checked ? "1" : "0"));
api("/api/llm-status").then((st) => {
  llmToggle.disabled = !st.available;
  llmHint.textContent = st.available ? "(IA locale, ~45 s)" : "(IA locale indisponible)";
  if (!st.available) llmToggle.checked = false;
}).catch(() => {});
