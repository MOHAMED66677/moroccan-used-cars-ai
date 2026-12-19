/* ==========================================================================
   Moroccan Used Cars AI — shared JavaScript (ES module). Every page does:
     <script type="module" src="/static/js/common.js"></script>
   and page scripts can:  import { api, renderMarkdown, icon, fmtMAD } from "/static/js/common.js";

   What it does automatically on every page:
     - injects the navigation bar into <header id="site-nav"></header>
     - injects the footer into <footer id="site-footer"></footer>
     - replaces <i data-icon="name"></i> by inline SVG icons
     - animates elements with class "reveal" when they scroll into view
     - animates numbers with [data-count-to] when they appear
   ========================================================================== */

/* ---------- Icons: inline SVG (Lucide style, stroke 2) ---------- */
const ICONS = {
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  car: '<path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/><circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>',
  gauge: '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
  message: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  chart: '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  "check-circle": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  "x-circle": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
  "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
  sparkles: '<path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/>',
  menu: '<path d="M4 6h16"/><path d="M4 12h16"/><path d="M4 18h16"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  wallet: '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/>',
  database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
  cpu: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>',
  zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
  "map-pin": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
  calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  fuel: '<path d="M3 22h12"/><path d="M4 9h10"/><path d="M14 22V4a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v18"/><path d="M14 13h2a2 2 0 0 1 2 2v2a2 2 0 0 0 4 0V9.83a2 2 0 0 0-.59-1.42L18 5"/>',
  cog: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.22 4.22l2.12 2.12M17.66 17.66l2.12 2.12M2 12h3M19 12h3M4.22 19.78l2.12-2.12M17.66 6.34l2.12-2.12"/>',
  road: '<path d="M4 22 8 2"/><path d="m20 22-4-20"/><path d="M12 4v2"/><path d="M12 10v3"/><path d="M12 17v3"/>',
  refresh: '<path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/><path d="M3 21v-5h5"/>',
  "thumbs-up": '<path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/>',
  handshake: '<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/>',
  ban: '<circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/>',
  brain: '<path d="M12 5a3 3 0 1 0-5.997.125 4 4 0 0 0-2.526 5.77 4 4 0 0 0 .556 6.588A4 4 0 1 0 12 18Z"/><path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.77 4 4 0 0 1-.556 6.588A4 4 0 1 1 12 18Z"/><path d="M12 5v13"/>',
  layers: '<path d="m12 2 10 5-10 5L2 7l10-5z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>',
  user: '<circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/>',
  heart: '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
  bot: '<path d="M12 8V4H8"/><rect x="4" y="8" width="16" height="12" rx="2"/><path d="M2 14h2M20 14h2M15 13v2M9 13v2"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  "trending-down": '<path d="m22 17-8.5-8.5-5 5L2 7"/><path d="M16 17h6v-6"/>',
};

/** Return an inline SVG string. Decorative by default (aria-hidden). */
export function icon(name, cls = "icon", label = "") {
  const body = ICONS[name] || ICONS.info;
  const a11y = label ? `role="img" aria-label="${escapeHtml(label)}"` : 'aria-hidden="true"';
  return `<svg class="${cls}" viewBox="0 0 24 24" ${a11y}>${body}</svg>`;
}

/** Replace every <i data-icon="name"> inside `root` by the SVG icon. */
export function hydrateIcons(root = document) {
  root.querySelectorAll("i[data-icon]").forEach((el) => {
    const wrap = document.createElement("span");
    wrap.innerHTML = icon(el.dataset.icon, el.className || "icon", el.dataset.label || "");
    el.replaceWith(wrap.firstElementChild);
  });
}

/* ---------- Text helpers ---------- */
export function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

/** 125000 -> "125 000 DH" */
export function fmtMAD(x) {
  return `${Math.round(x).toLocaleString("fr-FR").replace(/\u202f|\u00a0/g, " ")} DH`;
}
export function fmtInt(x) {
  return Math.round(x).toLocaleString("fr-FR").replace(/\u202f|\u00a0/g, " ");
}

/**
 * Turn the bot's simple text format into SAFE HTML.
 * Supported: **bold**, *italic* / _italic_, lines starting with "• " -> bullet list, blank line -> new paragraph.
 * The text is HTML-escaped FIRST, so a user message can never inject HTML (XSS protection).
 */
export function renderMarkdown(text) {
  const inline = (s) => escapeHtml(s)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])[*_](?!\s)(.+?)[*_](?=[\s).,!?:;]|$)/g, "$1<em>$2</em>");
  const blocks = String(text).trim().split(/\n\s*\n/);
  return blocks.map((block) => {
    const lines = block.split("\n");
    let html = "", list = [];
    const flush = () => { if (list.length) { html += `<ul>${list.map((l) => `<li>${inline(l)}</li>`).join("")}</ul>`; list = []; } };
    for (const line of lines) {
      const m = line.match(/^\s*[•\-]\s+(.*)$/);
      if (m) list.push(m[1]);
      else { flush(); if (line.trim()) html += `<p>${inline(line)}</p>`; }
    }
    flush();
    return html;
  }).join("");
}

/* ---------- API ---------- */
/** fetch JSON from our FastAPI backend; throws an Error with a French message on failure. */
export async function api(path, { method = "GET", body } = {}) {
  let res;
  try {
    res = await fetch(path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Impossible de joindre le serveur. Vérifiez qu'il est lancé (uvicorn app:app).");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join(", ") : data.detail;
    throw new Error(detail || `Erreur ${res.status}`);
  }
  return data;
}

/* ---------- Motion preference (live, not a one-time snapshot) ---------- */
const motionMQ = window.matchMedia("(prefers-reduced-motion: reduce)");
export const motion = { reduced: motionMQ.matches };
motionMQ.addEventListener("change", (e) => { motion.reduced = e.matches; });

/* ---------- Layout: nav + footer ---------- */
const LINKS = [
  { href: "/", label: "Accueil", icon: "car" },
  { href: "/verifier", label: "Vérifier une annonce", icon: "gauge" },
  { href: "/chat", label: "Conseiller IA", icon: "message" },
  { href: "/a-propos", label: "Données & modèles", icon: "chart" },
];

function renderNav() {
  const host = document.getElementById("site-nav");
  if (!host) return;
  const path = location.pathname.replace(/\/$/, "") || "/";
  host.className = "nav";
  host.innerHTML = `
    <div class="container">
      <a class="brand" href="/" aria-label="Moroccan Used Cars AI — accueil">
        <img class="brand-logo" src="/static/img/logo/logo-a-soleil.svg" alt="" width="38" height="38">
        <span class="brand-word"><b>MOROCCAN USED CARS<i>AI</i></b><small lang="ar">طوموبيلات مستعملة · المغرب</small></span>
      </a>
      <div class="nav-tools">
        <button class="theme-toggle" type="button" id="theme-toggle"></button>
        <button class="nav-toggle" aria-expanded="false" aria-controls="nav-links" aria-label="Ouvrir le menu">${icon("menu")}</button>
      </div>
      <ul class="nav-links" id="nav-links">
        ${LINKS.map((l) => `<li><a href="${l.href}" ${l.href === path ? 'aria-current="page"' : ""}>${l.label}</a></li>`).join("")}
      </ul>
    </div>`;
  // light / dark theme toggle (dark = default brand look). The choice is saved in localStorage.
  const themeBtn = host.querySelector("#theme-toggle");
  const paintThemeBtn = () => {
    const light = document.documentElement.dataset.theme === "light";
    themeBtn.innerHTML = icon(light ? "moon" : "sun");
    themeBtn.setAttribute("aria-label", light ? "Passer en mode sombre" : "Passer en mode clair");
  };
  themeBtn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("muc-theme", next);
    paintThemeBtn();
  });
  paintThemeBtn();
  const btn = host.querySelector(".nav-toggle");
  const list = host.querySelector(".nav-links");
  btn.addEventListener("click", () => {
    const open = list.classList.toggle("open");
    btn.setAttribute("aria-expanded", String(open));
    btn.setAttribute("aria-label", open ? "Fermer le menu" : "Ouvrir le menu");
    btn.innerHTML = icon(open ? "x" : "menu");
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && list.classList.contains("open")) { btn.click(); btn.focus(); }
  });
}

function renderFooter() {
  const host = document.getElementById("site-footer");
  if (!host) return;
  host.className = "footer";
  host.innerHTML = `
    <div class="container footer-inner">
      <div class="footer-cols">
        <div>
          <p class="footer-kicker">Moroccan Used Cars AI</p>
          <p>Le juste prix d'une voiture d'occasion au Maroc, estimé par une IA 100 % locale.</p>
        </div>
        <nav aria-label="Pied de page">
          <p class="footer-kicker">Explorer</p>
          ${LINKS.map((l) => `<a href="${l.href}">${l.label}</a>`).join("")}
        </nav>
        <div>
          <p class="footer-kicker">Projet</p>
          <p>Projet étudiant I2CTS — Université Privée de Marrakech.</p>
          <p>Données : MUCars-2024 (Mendeley Data, CC BY 4.0).</p>
          <p>Conseil indicatif, pas une garantie.</p>
        </div>
      </div>
      <p class="footer-word" aria-hidden="true">MOROCCAN USED CARS</p>
    </div>`;
  document.body.classList.add("has-curtain-footer");
}

/* ---------- Scroll reveal + count-up ---------- */
/** Call again after adding new .reveal / [data-count-to] elements to the page. */
export function setupReveal(root = document) {
  const els = root.querySelectorAll(".reveal:not(.in), [data-count-to]:not(.in)");
  if (!("IntersectionObserver" in window)) { els.forEach((el) => el.classList.add("in")); return; }
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      e.target.classList.add("in");
      if (e.target.dataset.countTo) countUp(e.target);
      io.unobserve(e.target);
    }
  }, { threshold: 0.15, rootMargin: "0px 0px -40px 0px" });
  els.forEach((el) => io.observe(el));
}

/** <span data-count-to="72782" data-suffix=" annonces" data-decimals="0"> */
export function countUp(el) {
  const target = parseFloat(el.dataset.countTo);
  const dec = parseInt(el.dataset.decimals || "0", 10);
  const suffix = el.dataset.suffix || "";
  const fmt = (v) => v.toLocaleString("fr-FR", { minimumFractionDigits: dec, maximumFractionDigits: dec }).replace(/\u202f|\u00a0/g, " ") + suffix;
  if (motion.reduced) { el.textContent = fmt(target); return; }
  const t0 = performance.now(), dur = 1400;
  const step = (now) => {
    const p = Math.min(1, (now - t0) / dur);
    el.textContent = fmt(target * (1 - Math.pow(1 - p, 3)));
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/* ---------- Smart header: hides when you scroll down, comes back when you scroll up ---------- */
function setupSmartHeader() {
  const nav = document.getElementById("site-nav");
  if (!nav) return;
  let lastY = window.scrollY, ticking = false;
  window.addEventListener("scroll", () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => {
      const y = window.scrollY;
      const menuOpen = nav.querySelector(".nav-links.open");
      if (y > lastY + 4 && y > 80 && !menuOpen) nav.classList.add("nav-hidden");     // going down
      else if (y < lastY - 4 || y <= 80) nav.classList.remove("nav-hidden");        // going up / near the top
      nav.classList.toggle("nav-scrolled", y > 10);
      lastY = y;
      ticking = false;
    });
  }, { passive: true });
  // keyboard users: show the header when something inside it gets focus
  nav.addEventListener("focusin", () => nav.classList.remove("nav-hidden"));
}

/* ---------- Boot ---------- */
renderNav();
setupSmartHeader();
renderFooter();
hydrateIcons();
setupReveal();
