"""
Conversation manager: the "brain" of the chatbot.

For each user message:
  1. NLU       : intent classifier (what does the user want?) + entity extraction (which details?)
  2. Decide    : which task (goal) are we working on? A short answer like "2016" continues the
                 current task; a new request changes the task.
  3. Memory    : store the details in the session "slots" (the bot remembers what was said).
  4. Missing?  : if a required detail is missing, ask for it (one question at a time).
  5. Tools     : when everything is there, call the tool and answer with a template.

Sessions are kept in memory (a dict), one per user, identified by a session id.
"""
import re
import uuid
from dataclasses import dataclass, field

import numpy as np

from . import templates as T
from .emotions import adapt, detect_emotion, detect_name
from .entities import Catalog, extract, extract_cars
from .intents import IntentClassifier
from .llm import LocalLLM, detect_language
from .text_utils import normalize
from .tools import CarTools

# Words that announce a comparison with the car we are talking about ("et par rapport à une Polo ?")
COMPARE_CUE = r"par rapport|compar|\bvs\b|versus|9arn|9aren|n9arn|mqarn|مقارن|قارن|نقارن|بالمقارنه"

TASKS = ("budget_search", "evaluate_listing", "predict_price", "compare_cars", "depreciation", "best_city")
CAR_SLOTS = ("brand", "model", "model_assumed", "year", "mileage_km", "fuel", "gearbox", "city")

# Required details for each task (asked in this order), and optional ones asked only once
REQUIRED = {
    "predict_price": ["brand", "model", "year"],
    "evaluate_listing": ["brand", "model", "year", "price"],
    "budget_search": ["budget"],
    "depreciation": ["brand", "model"],          # the year is optional (the value curve covers all ages)
    "best_city": ["brand", "model"],             # the year is optional (most common year of the model)
    "compare_cars": [],                          # handled by _compare_flow (it needs TWO cars)
}
OPTIONAL_ASK_ONCE = {"predict_price": ["mileage_km"], "evaluate_listing": ["mileage_km"], "budget_search": [],
                     "depreciation": [], "best_city": [], "compare_cars": []}


@dataclass
class Session:
    id: str
    goal: str = None                  # current task
    slots: dict = field(default_factory=dict)
    expecting: str = None             # the detail the bot just asked for
    asked: set = field(default_factory=set)   # optional details already asked (never ask twice)
    history: list = field(default_factory=list)
    mood: dict = field(default_factory=dict)  # emotional memory: name, frustration count, tips given...

    def clear(self):
        self.goal, self.slots, self.expecting, self.asked = None, {}, None, set()


class ConversationManager:
    def __init__(self):
        self.classifier = IntentClassifier()
        self.catalog = Catalog()
        self.tools = CarTools()
        self.llm = LocalLLM()          # optional: used only if Ollama is running (see chatbot/llm.py)
        self.use_llm = True
        self.sessions = {}
        b = self.tools.bundle
        by_age = self.tools.data.groupby("age")["price"].median()
        self.model_info = {"n_train": b["n_train"], "mae": b["metrics"]["MAE (MAD)"],
                           "median_err": b["metrics"]["Erreur médiane (%)"],
                           "value_10y": by_age.get(10, np.nan) / by_age.get(1, np.nan)}

    # ------------------------------------------------------------------------------------------
    def get_session(self, session_id=None) -> Session:
        if not session_id or session_id not in self.sessions:
            session_id = session_id or uuid.uuid4().hex[:12]
            self.sessions[session_id] = Session(id=session_id)
        return self.sessions[session_id]

    def handle(self, message: str, session_id=None, darija_llm: bool = False) -> dict:
        """darija_llm=True: if the user writes Darija, rewrite the answer in Darija with the local LLM (slow)."""
        s = self.get_session(session_id)
        emotion = detect_emotion(message)              # how does the user feel? (chatbot/emotions.py)
        name = detect_name(message)
        if name:
            s.mood.update(name=name, name_new=True)
        s.mood["unknown_now"] = False
        intent, conf = self.classifier.predict(message)
        ents = extract(message, self.catalog, known_brand=s.slots.get("brand"))
        language = detect_language(message)
        llm_info = {"available": self.use_llm and self.llm.available(), "understand": False, "rewrite": False}

        # (optional) LLM job 1: our classifier is unsure and found nothing useful -> ask the LLM
        nothing_found = not (ents.brand or ents.model or ents.year or ents.price or ents.mileage_km
                             or ents.bare_numbers or ents.skip or ents.any_value or ents.reset)
        # (a message that only expresses a feeling - "nta ma fahem walo" - is not a task: the emotion module answers it)
        if llm_info["available"] and (intent == "unknown" or conf < 0.5) and nothing_found and not emotion.name:
            helped = self._llm_understand(message, ents, s)
            if helped:
                intent, conf = helped, 0.6          # 0.6 = "understood by the LLM" (shown in the website)
                llm_info["understand"] = True
                llm_info["ms"] = self.llm.last_ms

        s.history.append({"user": message, "intent": intent, "confidence": round(conf, 2)})
        reply, result, result_type = self._respond(s, message, intent, conf, ents)

        # Emotional intelligence: acknowledge the feeling, adapt the help, never change the facts
        s.mood["unknown_streak"] = s.mood.get("unknown_streak", 0) + 1 if s.mood["unknown_now"] else 0
        reply = adapt(reply, emotion, s.mood, language, intent, result_type, result, T.DISCLAIMER,
                      T.CAPABILITIES, pending=self._reminder(s) if s.mood["unknown_now"] else "")

        # (optional) LLM job 2: the user writes Darija -> rewrite our French answer in Darija.
        # The guardrail inside rewrite() refuses any answer whose numbers differ from ours.
        if llm_info["available"] and darija_llm and language != "fr":
            disclaimer = "\n\n" + T.DISCLAIMER if T.DISCLAIMER in reply else ""
            darija = self.llm.rewrite(reply, message, language)
            if darija:
                reply = darija + disclaimer
                llm_info["rewrite"] = True
            llm_info["ms"] = (llm_info.get("ms") or 0) + (self.llm.last_ms or 0)
        s.history[-1]["bot"] = reply
        # display names for the website ("GOLF 7" -> "Golf 7"); the raw names stay in the session
        slots = {k: (T.display_name(v) if k in ("brand", "model", "brand_pref") and isinstance(v, str) else v)
                 for k, v in s.slots.items() if not k.startswith("compare_")}
        return {"session_id": s.id, "reply": reply, "intent": intent, "confidence": round(conf, 2),
                "entities": ents.found(), "goal": s.goal, "slots": slots,
                "language": language, "llm": llm_info, "emotion": emotion.to_dict(),
                "result": result, "result_type": result_type}

    # ------------------------------------------------------------------------------------------
    def _respond(self, s: Session, message, intent, conf, ents):
        if ents.reset:
            s.clear()
            return T.RESET, None, None

        # "kima kant" / "n'importe" when we asked for a brand or a model: the user has no preference,
        # so the right task is "cars in my budget" (an exact price needs an exact car)
        if ents.any_value and s.expecting in ("brand", "model"):
            s.goal = "budget_search"
            s.slots.pop("brand_pref", None)
            if not s.slots.get("budget") and s.slots.get("price"):
                s.slots["budget"] = s.slots.pop("price")
            s.expecting = None
            question = self._next_question(s)
            if question:
                return "D'accord, sans préférence de marque  " + question, None, None
            r = self.tools.cars_in_budget(s.slots["budget"], fuel=s.slots.get("fuel"), gearbox=s.slots.get("gearbox"),
                                          usage=s.slots.get("usage"))
            return T.budget(r), r, "budget"

        # comparisons need TWO cars: they have their own small flow
        compared = self._compare_flow(s, message, intent, conf)
        if compared:
            return compared

        has_car_info = bool(ents.brand or ents.model or ents.year or ents.mileage_km)
        answers_question = s.expecting is not None and self._answers_expected(s, ents)
        short = len(message.split()) <= 6

        # ---- 2. decide the goal ----
        gives_details = has_car_info or ents.fuel or ents.gearbox or ents.city or ents.price
        if answers_question and short:
            pass                                             # e.g. "2016" -> continue the current task
        elif s.goal and short and gives_details and not (intent in TASKS and conf >= 0.85):
            pass                                             # e.g. "90000 km" or "automatique" -> same task
        elif s.expecting and intent in TASKS and intent != s.goal and conf < 0.75:
            pass                                             # weak guess while we wait for an answer: stay
        elif intent in TASKS:
            new_goal = intent
            car_known = has_car_info or s.slots.get("model")
            if intent == "predict_price" and ents.price and car_known:
                new_goal = "evaluate_listing"                # a car + a price = evaluate the listing
            if intent == "budget_search" and ents.price and ents.model:
                new_goal = "evaluate_listing"                # "Golf 7 b 15 mlyon" is a listing, not a budget
            if new_goal != s.goal:
                s.expecting = None
            s.goal = new_goal
        elif intent in ("greeting", "thanks", "explain_factors"):
            text = {"greeting": lambda: T.greeting(with_capabilities=s.goal is None),
                    "thanks": T.thanks,
                    "explain_factors": lambda: T.explain(self.model_info)}[intent]()
            return text + self._reminder(s), None, None
        else:                                                # unknown intent
            if has_car_info or ents.price or ents.bare_numbers or ents.fuel or ents.gearbox:
                if not s.goal:                               # guess the task from the entities
                    if ents.price and (has_car_info or s.slots.get("model")):
                        s.goal = "evaluate_listing"
                    elif has_car_info:
                        s.goal = "predict_price"
                    elif ents.price:
                        s.goal = "budget_search"
            else:
                s.mood["unknown_now"] = True
                return T.unknown() + self._reminder(s), None, None
            if not s.goal:
                s.mood["unknown_now"] = True
                return T.unknown(), None, None

        # ---- 3. memory: save the new details ----
        before = dict(s.slots)
        asked_before = s.expecting
        self._update_slots(s, ents)
        changed = s.slots != before

        # ---- 4. ask for a missing detail ----
        question = self._next_question(s)
        if question:
            # the user gave a detail but not the one we asked for -> confirm we saved it
            if changed and asked_before and s.expecting == asked_before:
                question = "Noté  " + question
            return question, None, None

        # ---- 5. call the tool ----
        s.expecting = None
        car = {k: s.slots.get(k) for k in CAR_SLOTS}
        if s.goal == "predict_price":
            r = self.tools.predict_price(car)
            return T.prediction(car, r), r, "prediction"
        if s.goal == "evaluate_listing":
            r = self.tools.evaluate_listing(car, s.slots["price"])
            return T.evaluation(car, r), r, "evaluation"
        if s.goal == "budget_search":
            r = self.tools.cars_in_budget(s.slots["budget"], fuel=s.slots.get("fuel"),
                                          gearbox=s.slots.get("gearbox"), brand=s.slots.get("brand_pref"),
                                          usage=s.slots.get("usage"))
            return T.budget(r), r, "budget"
        if s.goal == "depreciation":
            r = self.tools.depreciation(car)
            return T.depreciation(r), r, "depreciation"
        if s.goal == "best_city":
            r = self.tools.best_city(car)
            return T.cities(r), r, "cities"
        if s.goal == "compare_cars":
            s.expecting = "compare"
            return T.QUESTIONS["compare"], None, None
        return T.unknown(), None, None

    # ------------------------------------------------------------------------------------------
    def _compare_flow(self, s: Session, message, intent, conf):
        """Compare two cars. Sources of the two cars, in order:
        the message itself ("Logan wla Sandero ?"), the first car given earlier ("compare_a"),
        or the car we were already talking about ("et par rapport à une Sandero ?")."""
        waiting = s.goal == "compare_cars" and s.expecting in ("car2", "compare")
        if waiting and intent in TASKS and intent != "compare_cars" and conf >= 0.75:
            s.goal, s.expecting = None, None              # clear change of topic: leave the comparison
            s.slots.pop("compare_a", None)
            return None
        cars = extract_cars(message, self.catalog)
        cue = cars and s.slots.get("model") and re.search(COMPARE_CUE, normalize(message))
        if not (intent == "compare_cars" or waiting or len(cars) >= 2 or cue):
            return None                                   # not a comparison
        if waiting and s.expecting == "car2" and s.slots.get("compare_a"):
            cars = [s.slots["compare_a"]] + [c for c in cars if c["model"] != s.slots["compare_a"]["model"]]
        elif len(cars) < 2 and s.slots.get("model"):
            current = {"brand": s.slots["brand"], "model": s.slots["model"], "year": s.slots.get("year"),
                       "model_assumed": s.slots.get("model_assumed")}
            if not cars or cars[0]["model"] != current["model"]:
                cars = [current] + cars
        s.goal = "compare_cars"
        if len(cars) >= 2:
            s.expecting = None
            s.slots.pop("compare_a", None)
            a, b = cars[0], cars[1]
            if not a.get("year") and b.get("year"):
                a = {**a, "year": b["year"]}
            r = self.tools.compare_cars(a, b)
            return T.comparison(r), r, "comparison"
        if len(cars) == 1:
            s.slots["compare_a"] = cars[0]
            s.expecting = "car2"
            others = [m for m in self.catalog.popular_models(cars[0]["brand"], 4)
                      if m.lower() != T.display_name(cars[0]["model"]).lower()][:3]
            return T.QUESTIONS["car2"].format(car=T.car_label(cars[0]), examples=", ".join(others) + "…"), None, None
        if waiting:                                       # still no car: ask again (with a reminder of the format)
            return "Je n'ai pas reconnu de voiture. " + T.QUESTIONS["compare"], None, None
        s.expecting = "compare"
        return T.QUESTIONS["compare"], None, None

    # ------------------------------------------------------------------------------------------
    def _llm_understand(self, message, ents, s):
        """Ask the LLM what the user wants. We keep ONLY the intent and the "any brand" flag:
        in our tests the 2B model misreads Darija numbers, so numbers always come from our own rules."""
        data = self.llm.understand(message)
        if not data:
            return None
        ents.any_value = ents.any_value or data.get("any_brand") is True
        intent = data.get("intent")
        valid = {"budget_search", "evaluate_listing", "predict_price", "explain_factors", "greeting", "thanks",
                 "compare_cars", "depreciation", "best_city"}
        return intent if intent in valid else None

    def _answers_expected(self, s: Session, e) -> bool:
        """Does this message contain the detail the bot just asked for?"""
        slot = s.expecting
        if e.skip or (e.any_value and slot in ("brand", "model")):
            return True
        if slot in ("price", "budget"):
            return bool(e.price or e.bare_numbers)
        if slot == "mileage_km":
            return bool(e.mileage_km or e.bare_numbers)
        if slot == "year":
            return bool(e.year)
        return bool(getattr(e, slot, None))

    def _update_slots(self, s: Session, e):
        sl = s.slots
        # A different car resets the old car details (but not the budget / price)
        if e.brand and sl.get("brand") and e.brand != sl["brand"]:
            for k in CAR_SLOTS:
                sl.pop(k, None)
        if e.model and sl.get("model") and e.model != sl["model"]:
            for k in ("year", "mileage_km", "model_assumed"):
                sl.pop(k, None)
            sl.pop("price", None)

        if s.goal == "budget_search" and e.brand and not e.model:
            sl["brand_pref"] = e.brand                       # "budget 80k, je veux une Peugeot"
        for k in ("brand", "model", "year", "mileage_km", "fuel", "gearbox", "city"):
            v = getattr(e, k)
            if v is not None:
                sl[k] = v
        if e.model:
            sl["model_assumed"] = e.model_assumed
        if e.usage:
            sl["usage"] = e.usage                            # famille / ville / suv ... (budget search filter)

        # Money: asking price or budget, depending on the task
        money_slot = "budget" if s.goal == "budget_search" else "price"
        if e.price:
            sl[money_slot] = e.price

        # Numbers without unit: use them for the question the bot just asked
        if e.bare_numbers and s.expecting in ("price", "budget", "mileage_km") and not (e.price or e.mileage_km):
            n = e.bare_numbers[0]
            if s.expecting in ("price", "budget"):
                # Moroccan habits: "6" = 6 mlyon = 60 000 DH, "95" = 95 alf = 95 000 DH, "95000" = 95 000 DH
                sl[s.expecting] = int(n * 10_000 if n < 10 else n * 1000 if n < 1000 else n)
            else:
                sl["mileage_km"] = int(n * 1000 if n < 1000 else n)     # "150" -> 150 000 km
        elif e.bare_numbers and not e.price and s.goal in ("budget_search", "evaluate_listing"):
            big = [n for n in e.bare_numbers if n >= 5000]
            if big and not sl.get(money_slot):
                sl[money_slot] = int(big[0])                            # "Logan 2018 95000" -> price

        if e.skip and s.expecting:
            s.asked.add(s.expecting)                                    # "je ne sais pas" -> don't ask again

    def _next_question(self, s: Session):
        sl = s.slots
        for slot in REQUIRED[s.goal]:
            if not sl.get(slot):
                s.expecting = slot
                return self._question(slot, sl)
        for slot in OPTIONAL_ASK_ONCE[s.goal]:
            if not sl.get(slot) and slot not in s.asked:
                s.asked.add(slot)
                s.expecting = slot
                return self._question(slot, sl)
        return None

    def _question(self, slot, sl):
        if slot == "model":
            ex = ", ".join(self.catalog.popular_models(sl["brand"], 4)) + "…"
            return T.QUESTIONS["model"].format(brand=T.display_name(sl["brand"]), examples=ex)
        if slot == "year":
            return T.QUESTIONS["year"].format(car=T.car_label({"brand": sl.get("brand"), "model": sl.get("model")}))
        return T.QUESTIONS[slot]

    def _reminder(self, s: Session) -> str:
        """After a greeting/thanks in the middle of a task, repeat the pending question."""
        if s.expecting and s.goal:
            return "\n\n" + self._question(s.expecting, s.slots)
        return ""
