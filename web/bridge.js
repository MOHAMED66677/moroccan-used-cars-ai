// bridge.js — online version without a server: answers the page's fetch("/api/...") calls.
// Fixed data comes from JSON files; the chatbot and the price check run in worker.js (Python in the browser).
(() => {
  const BASE = new URL("..", document.currentScript.src).href;          // .../moroccan-used-cars-ai/
  const KEY = "muc.session", realFetch = window.fetch.bind(window), waiting = new Map();
  let worker, state = "idle", nextId = 1, toast;

  const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });

  function notice(text) {                                               // small loading message
    if (!text) { toast?.remove(); toast = null; return; }
    if (!toast) {
      toast = document.createElement("div");
      toast.setAttribute("role", "status");
      toast.style.cssText = "position:fixed;left:16px;right:16px;top:calc(var(--nav-h) + 12px);margin-inline:auto;width:fit-content;z-index:40;" +   // under the menu, never over the text box
        "padding:10px 18px;border-radius:14px;background:var(--text);color:var(--bg);font:600 .9rem/1.35 var(--font);text-align:center;pointer-events:none";
      document.body.append(toast);
    }
    toast.textContent = text;
  }

  function start() {
    if (worker) return;
    state = "loading";
    notice("Chargement de l'IA… environ 10 secondes");
    worker = new Worker(BASE + "web/worker.js", { type: "module" });
    const fail = () => {
      if (state === "failed") return;
      state = "failed";
      notice("L'IA n'a pas pu se charger. Vérifiez votre connexion et rechargez la page.");
      for (const done of waiting.values()) done({ status: 503, data: { detail: "L'IA n'a pas pu se charger. Rechargez la page." } });
      waiting.clear();
    };
    worker.onerror = fail;
    worker.onmessage = ({ data }) => {
      if (data.type === "ready") { state = "ready"; notice(""); }
      else if (data.type === "failed") { console.error(data.error); fail(); }
      else { waiting.get(data.id)?.(data); waiting.delete(data.id); }
    };
  }

  async function python(path, text) {
    start();
    if (state === "failed") return json({ detail: "L'IA n'a pas pu se charger. Rechargez la page." }, 503);
    const body = JSON.parse(text);
    if (path === "/api/chat" && body.session_id) {
      const s = JSON.parse(sessionStorage.getItem(KEY) || "null");
      if (s?.id === body.session_id) body._saved = s.state;
    }
    const id = nextId++;
    const r = await new Promise((done) => { waiting.set(id, done); worker.postMessage({ id, path, body: JSON.stringify(body) }); });
    if (r.data._saved) {
      sessionStorage.setItem(KEY, JSON.stringify({ id: r.data.session_id, state: r.data._saved }));
      delete r.data._saved;
    }
    return json(r.data, r.status);
  }

  let example;                                                          // the home page's fixed example, computed in advance
  window.fetch = async (input, init = {}) => {
    const path = typeof input === "string" ? input : "";
    if (!path.startsWith("/api/")) return realFetch(input, init);
    if (path === "/api/about" || path === "/api/catalog") {
      const load = () => realFetch(`${BASE}data/${path.slice(5)}.json`);
      return load().catch(() => new Promise((r) => setTimeout(r, 1500)).then(load))       // weak connection: try twice
        .catch(() => json({ detail: "La connexion a été coupée. Rechargez la page." }, 503));
    }
    if (path === "/api/llm-status") return json({ available: false, model: null });
    if (path === "/api/evaluate") {
      example ??= realFetch(BASE + "data/example.json").then((r) => r.json()).catch(() => null);
      const e = await example;
      if (e && JSON.stringify(e.body) === init.body) return json(e.reply);
    }
    return python(path, init.body);
  };

  // pages that need Python: start loading at once, before the first question
  if (/\/(chat|verifier)(\.html)?$/.test(location.pathname)) addEventListener("DOMContentLoaded", start);
})();
