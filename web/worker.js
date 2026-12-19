// worker.js — runs Python (Pyodide) in a background thread so that the page never freezes.
// "pyc" = the precompiled build: the chatbot is ready about twice as fast as with the "full" one
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/pyc/pyodide.mjs";

const t0 = performance.now(), step = (name) => console.info(`[IA] ${name} : ${((performance.now() - t0) / 1000).toFixed(1)} s`);
const ready = (async () => {
  const [py, zip] = await Promise.all([
    loadPyodide({ packages: ["numpy", "pandas"] }),
    fetch(new URL("engine.zip", import.meta.url)).then((r) => { if (!r.ok) throw new Error("engine.zip " + r.status); return r.arrayBuffer(); }),
  ]);
  step("Python");
  py.unpackArchive(zip, "zip", { extractDir: "/home/pyodide/site" });
  py.runPython("import sys; sys.path.insert(0, '/home/pyodide/site'); import engine");
  step("chatbot prêt");
  return py.pyimport("engine");
})();
ready.then(() => postMessage({ type: "ready" }), (e) => postMessage({ type: "failed", error: String(e) }));

onmessage = async ({ data: { id, path, body } }) => {
  try {
    postMessage({ id, ...JSON.parse((await ready).call(path, body)) });
  } catch (e) {
    console.error(e);
    postMessage({ id, status: 500, data: { detail: "L'IA n'a pas pu répondre. Rechargez la page et réessayez." } });
  }
};
