"""
llm.py — optional local LLM (Atlas-Chat, a Moroccan Darija model) running in Ollama.

The LLM is a HELPER, never the boss:
  * our own pipeline (intent classifier + entities + conversation manager) keeps the memory and decides
    which tool to call;
  * every price comes from our XGBoost tools, never from the LLM.

The LLM has one job, understand(): when our classifier is not sure, read the message and return its INTENT.
Measured on our laptop: Atlas-Chat-2B understands the meaning well but reads Darija numbers badly
("6 lmlyon" -> 10 000 DH instead of 60 000), so we keep ONLY the intent and the "any brand" flag:
all numbers come from our regex rules (chatbot/entities.py), which are tested.
The Darija ANSWERS do not need it: they are written by hand in chatbot/darija.py (instant, same numbers).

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

# Words that show the user writes Darija in Latin letters
DARIJA_WORDS = r"\b(bghit|bghina|bghiti|baghi|baghya|chhal|chhall|ch7al|wach|wech|3andi|3ndi|3endi|mlyon|mlyoun|melyoun|alf|tomobil|" \
               r"tomobilat|tonobil|nchri|nchriha|nakhod|nakhodha|nbi3|mzyan|mzyana|chno|chnou|chnu|ach|kifach|3lach|dyal|dyali|" \
               r"khoya|khouya|sahbi|bzaf|walakin|daba|safi|wakha|labas|salam|slm|choukran|chokran|l9it|ghalya|ghali|rkhisa|rkhissa|" \
               r"rkhas|fin|fina|ina|kayn|kayna|hodod|kima|wla|ola|wela|chkoun|hsen|hssen|ahsan|taman|nta|ana|smiti|walo|chwiya|" \
               r"tswa|katswa|katn9ss|katkhser|nsewwel|l3ayla|lmdina|iyeh|bslama|mrhba|khayef|khayfa|lbayaa)\b"
# 3, 7 and 9 used as letters inside a word ("m9ele9", "ch7al", "3likom") are Darija too ("208", "95k", "3mois" are not)
DARIJA_DIGIT = r"\b(?!\d+(?:mois|ans|places|portes|jours|eme))(?:[a-z]+[379]+[a-z]+\w*|[379][a-z]{3,}\w*)\b"
FRENCH_WORDS = r"\b(je|tu|il|elle|vous|nous|une?|les?|des|du|est|et|ou|pour|avec|dans|sur|quel(le)?s?|combien|bonjour|bonsoir|" \
               r"merci|voiture|acheter|vendre|prix|cher|chere|bon|bonne|vaut|veux|cherche|mon|ma|mes|moi|oui|non|pas|quoi|qu)\b"


def detect_language(text: str) -> str:
    """'darija_ar' (Arabic script), 'darija' (Latin letters) or 'fr'."""
    if re.search(r"[\u0600-\u06ff]", text):
        return "darija_ar"
    t = normalize(text)
    return "darija" if re.search(DARIJA_WORDS, t) or re.search(DARIJA_DIGIT, t) else "fr"


def reply_language(text: str, previous: str = "fr") -> str:
    """Language of the answer. A neutral message ("2016", "120000 km", "golf 7") keeps the language of the conversation."""
    found = detect_language(text)
    if found == "fr" and not re.search(FRENCH_WORDS, normalize(text)):
        return previous
    return found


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
