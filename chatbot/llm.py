"""
llm.py — optional local LLM (Atlas-Chat, a Moroccan Darija model) running in Ollama.

The LLM is a HELPER, never the boss:
  * our own pipeline (intent classifier + entities + conversation manager) keeps the memory and decides
    which tool to call;
  * every price comes from our XGBoost tools, never from the LLM.

The LLM has two jobs:
  1. understand(): when our classifier is not sure, read the message and return its INTENT as JSON.
     Measured on our laptop: Atlas-Chat-2B understands the meaning well but reads Darija numbers badly
     ("6 lmlyon" -> 10 000 DH instead of 60 000), so we keep ONLY the intent and the "any brand" flag:
     all numbers come from our regex rules (chatbot/entities.py), which are tested.
  2. rewrite(): when the user writes in Darija, turn our French answer into natural Darija.
     GUARDRAIL: every number in the LLM answer must exist in our answer, and the recommendation
     (Acheter / Négocier / Ne pas acheter) must be the same, otherwise we keep our own answer.
     Measured speed on an Intel i5-8265U without GPU: ~20 s to understand, ~45 s to rewrite a verdict,
     so the Darija rewrite is an option the user switches on in the chat page.

If Ollama is not running, too slow or answers nonsense, everything falls back to the normal bot.
Ollama runs at http://127.0.0.1:11434 ; we call it with Python's standard library (no extra package).
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

from .text_utils import normalize

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("CAR_ADVISOR_LLM", "atlas-chat")      # name given with "ollama create"
TIMEOUT_UNDERSTAND = 40      # seconds
TIMEOUT_REWRITE = 60

# Words that show the user writes Darija in Latin letters
DARIJA_WORDS = r"\b(bghit|bghina|chhal|ch7al|wach|3andi|3ndi|mlyon|mlyoun|melyoun|alf|tomobil|tonobil|nchri|" \
               r"nchriha|mzyan|mzyana|chno|chnou|kifach|3lach|dyal|dyali|khoya|bzaf|walakin|daba|safi|" \
               r"labas|salam|choukran|chokran|l9it|ghalya|rkhisa|fin|kayn|kayna|hodod|kima)\b"


def detect_language(text: str) -> str:
    """'darija_ar' (Arabic script), 'darija' (Latin letters) or 'fr'."""
    if re.search(r"[\u0600-\u06ff]", text):
        return "darija_ar"
    if len(re.findall(DARIJA_WORDS, normalize(text))) >= 1:
        return "darija"
    return "fr"


class LocalLLM:
    def __init__(self, model=MODEL, url=OLLAMA_URL):
        self.model, self.url = model, url
        self._available, self._checked_at = False, 0.0
        self.last_ms = None                     # duration of the last call (shown in the website)

    # ------------------------------------------------------------------ connection
    def available(self) -> bool:
        """Is Ollama running with our model? (cached 30 s so we don't ask at every message)"""
        if time.time() - self._checked_at < 30:
            return self._available
        self._checked_at = time.time()
        try:
            with urllib.request.urlopen(f"{self.url}/api/tags", timeout=2) as r:
                names = [m["name"] for m in json.load(r).get("models", [])]
            self._available = any(n.split(":")[0] == self.model for n in names)
        except (urllib.error.URLError, OSError, ValueError):
            self._available = False
        return self._available

    def _chat(self, messages, timeout, json_mode=False, max_tokens=300) -> str:
        body = {"model": self.model, "messages": messages, "stream": False,
                "options": {"temperature": 0.2, "num_predict": max_tokens, "num_ctx": 2048},
                "keep_alive": "30m"}             # keep the model in memory between messages
        if json_mode:
            body["format"] = "json"
        req = urllib.request.Request(f"{self.url}/api/chat", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.load(r)["message"]["content"]
        self.last_ms = int((time.time() - t0) * 1000)
        return out.strip()

    # ------------------------------------------------------------------ job 1: understand
    def understand(self, text: str):
        """Return a dict {intent, brand, model, year, mileage_km, money_dh, any_brand} or None."""
        system = (
            "You extract information from messages written by Moroccan users about used cars. "
            "Messages can be in French or Moroccan Darija (Arabic or Latin letters). "
            "Darija money: 1 'mlyon' / 'مليون' = 10000 dirhams; 'alf' / 'الف' = 1000 dirhams. "
            "Answer ONLY with JSON with these keys: "
            '{"intent": one of ["budget_search","evaluate_listing","predict_price","explain_factors",'
            '"compare_cars","depreciation","best_city","greeting","thanks","unknown"], "brand": string or null, "model": string or null, '
            '"year": integer or null, "mileage_km": integer or null, "money_dh": integer or null, '
            '"any_brand": true or false}. '
            "budget_search = the user wants car ideas for an amount of money; evaluate_listing = a specific car "
            "with an asking price; predict_price = the value of a specific car; "
            "compare_cars = which of two cars is better; depreciation = how much value a car loses per year; "
            "best_city = in which city a car is cheaper; unknown = not about cars.")
        try:
            raw = self._chat([{"role": "system", "content": system}, {"role": "user", "content": text}],
                             TIMEOUT_UNDERSTAND, json_mode=True, max_tokens=150)
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except Exception:                       # timeout, bad JSON, Ollama stopped... -> no help
            return None

    # ------------------------------------------------------------------ job 2: rewrite in Darija
    def rewrite(self, answer_fr: str, user_text: str, language: str):
        """Rewrite our French answer in Darija. Returns None if the result breaks the guardrail."""
        script = "Arabic letters" if language == "darija_ar" else "Latin letters (like 'bghit', 'chhal', 'mzyan')"
        system = (
            "You are Moroccan Used Cars AI, a friendly Moroccan used-car advisor. Rewrite the ANSWER below in "
            f"Moroccan Darija written in {script}. Keep it short and natural. "
            "Keep EXACTLY the same numbers, prices (DH), years, percentages and car names. "
            "Do not add any new number, price, or advice. Keep the recommendation word "
            "(Acheter / Négocier / Ne pas acheter) unchanged.")
        facts = re.sub(r"\n\n\s*\*Ceci est un conseil.*$", "", answer_fr, flags=re.S)      # the disclaimer is added back by us
        try:
            out = self._chat([{"role": "system", "content": system},
                              {"role": "user", "content": f"USER MESSAGE: {user_text}\n\nANSWER:\n{facts}"}],
                             TIMEOUT_REWRITE, max_tokens=320)
        except Exception:
            return None
        return out if numbers_preserved(facts, out) else None


def _numbers(text: str) -> set:
    """All numbers in a text, '150 000' and '150000' counted the same, small numbers ignored."""
    text = re.sub(r"(\d)[\s\u202f\u00a0.](?=\d{3}\b)", r"\1", text)
    return {n for n in re.findall(r"\d+", text) if int(n) >= 100}


DECISIONS = ("ne pas acheter", "negocier", "acheter")


def _decision(text: str):
    t = normalize(text)
    return next((d for d in DECISIONS if f"recommandation : {d}" in t or f"recommandation: {d}" in t), None)


def numbers_preserved(source: str, rewritten: str) -> bool:
    """GUARDRAIL: the rewritten text may not contain a number that is not in the source,
    it must keep the main numbers (at least the 2 first prices) and the same recommendation."""
    src, out = _numbers(source), _numbers(rewritten)
    if not out <= src:                     # a new number appeared -> the LLM invented something
        return False
    if _decision(source) and _decision(source) != _decision(rewritten):
        return False                       # "Négocier" must not become "Acheter"
    main = [n for n in re.findall(r"\d+", re.sub(r"(\d)[\s\u202f\u00a0.](?=\d{3}\b)", r"\1", source)) if int(n) >= 1000][:2]
    return all(n in out for n in main)
