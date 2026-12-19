"""
test_darija.py — checks the Darija answers (run: python test_darija.py).

  1. 400 random cars + every tool: the Darija answer (both scripts) gives the same numbers, the same decision
     and the same number of warnings as the French one;
  2. real conversations: right language, right script, no French sentence left over.
"""
import random
import re
import sys

from chatbot import templates as FR
from chatbot.darija import Darija, voice
from chatbot.emotions import FR_TEXTS, detect_emotion, negotiation_plan
from chatbot.llm import reply_language
from chatbot.manager import ConversationManager

bot = ConversationManager()
bot.use_llm = False
DA, AR = voice("darija"), voice("darija_ar")
failures = 0


def check(name, ok, detail=""):
    global failures
    failures += not ok
    print(("  OK   " if ok else "  FAIL ") + name + (f"  -> {detail}" if not ok else ""))


def numbers(text):
    """'159 300 DH', '6.7 %' -> {'159300', '6.7'}. Digits used as letters ("m3a9oul", "3la") do not count."""
    text = re.sub(r"(?<![\w.])\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?!\d)", lambda m: re.sub(r"\s", "", m[0]), text.replace("*", ""))
    return set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w]|\.\d)", text))


def big(ns):
    return {n for n in ns if float(n) >= 100}


# French words that must not appear in a Darija answer (French car words that Moroccans really use are fine)
FRENCH = re.compile(r"\b(vous|votre|est|sont|pour|avec|une|voiture|estimé|selon|vendeur|je|nous|prix|plus|moins|fiabilité|acheter|négocier|"
                    r"demandé|valeur|chère|recommandation|bonne|désolé|quel|quelle)\b", re.I)


def french_left(text):
    return FRENCH.findall(text.replace("Vérifier une annonce", "").replace("Moroccan Used Cars AI", ""))


# ---------------------------------------------------------------------------------------------- 1. same facts
print("Same numbers, decision and warnings as in French")
assert set(DA.EQ) == set(AR.EQ) == set(FR_TEXTS), "a sentence is missing"
assert all(set(v.EQ["SUPPORT"]) == set(FR_TEXTS["SUPPORT"]) and set(v.QUESTIONS) == set(FR.QUESTIONS) for v in (DA, AR))
rng, problems, seen = random.Random(5), [], {"decisions": set(), "warnings": set()}
rows = bot.tools.data.sample(400, random_state=3).to_dict("records")
DECISION = {"Acheter": ("CHRIHA", "شريها"), "Négocier": ("TFAWED", "تفاوض"), "Ne pas acheter": ("MA TCHRIHACH", "ما تشريهاش")}


def compare(kind, fr, answers, extra=lambda text, i: True):
    for i, text in enumerate(answers):
        a, b = numbers(fr), numbers(text)
        if not b <= a or big(a) != big(b) or french_left(text) or not extra(text, i):
            problems.append((kind, "ar" if i else "latin", sorted(b - a), sorted(big(a) - big(b)), french_left(text), text[:160]))


for row in rows:
    car = {"brand": row["brand"], "model": row["model"], "year": int(row["year"]), "model_assumed": rng.random() < 0.2,
           "mileage_km": rng.choice([None, int(row["mileage_km"]), 9_000, 320_000])}
    r = bot.tools.predict_price(car)
    compare("prediction", FR.prediction(car, r), [v.prediction(car, r) for v in (DA, AR)])
    r = bot.tools.evaluate_listing(car, float(round(r["fair_price"] * rng.choice([0.5, 0.8, 0.97, 1.0, 1.12, 1.25, 1.6]), -2)))
    seen["decisions"].add(r["decision"]); seen["warnings"] |= {w[:22] for w in r["warnings"]}
    title = {i: f"**{('Nasi7ti : ', 'نصيحتي: ')[i]}{DECISION[r['decision']][i]}" for i in (0, 1)}
    notes = lambda t: t.split(("**Rod lbal**", "**رد البال**")["رد البال" in t])[-1].split("\n\n")[0].count("•") if "Rod lbal" in t or "رد البال" in t else 0
    compare("evaluation", FR.evaluation(car, r), [v.evaluation(car, r) for v in (DA, AR)],
            lambda t, i: t.startswith(title[i]) and notes(t) == len(r["warnings"]))
    p = negotiation_plan(r)
    if not p["opening"] <= p["target"] <= max(p["walk_away"], p["target"]) or p["opening"] > r["asking_price"] or p["walk_away"] > r["asking_price"] + 250:
        problems.append(("negotiation", p, r["asking_price"], r["fair_price"]))
    compare("negotiation", FR_TEXTS["NEGOTIATION"](r), [v.negotiation(r) for v in (DA, AR)])
for row in rows[:40]:
    car = {"brand": row["brand"], "model": row["model"], "year": rng.choice([None, int(row["year"])]), "mileage_km": rng.choice([None, 150_000])}
    r = bot.tools.depreciation(car); compare("depreciation", FR.depreciation(r), [v.depreciation(r) for v in (DA, AR)])
    r = bot.tools.best_city(car); compare("cities", FR.cities(r), [v.cities(r) for v in (DA, AR)])
    other = rng.choice(rows)
    r = bot.tools.compare_cars(car, {"brand": other["brand"], "model": other["model"]}); compare("comparison", FR.comparison(r), [v.comparison(r) for v in (DA, AR)])
for budget in (3_000, 40_000, 80_000, 120_000, 300_000):
    for kw in ({}, {"fuel": "Diesel"}, {"gearbox": "Automatic"}, {"brand": "Peugeot"}, *({"usage": u} for u in ("famille", "ville", "suv", "luxe", "economique", "premiere"))):
        r = bot.tools.cars_in_budget(budget, **kw); compare("budget", FR.budget(r), [v.budget(r) for v in (DA, AR)])
compare("explain", FR.explain(bot.model_info), [v.explain(bot.model_info) for v in (DA, AR)])
check(f"{len(rows)} cars, all tools, both scripts", not problems, f"{len(problems)} problems, first: {problems[:3]}")
check("every decision was tested", len(seen["decisions"]) == 3, seen)
check("every kind of warning was tested", len(seen["warnings"]) >= 6, seen)

fixed = [t for v in (DA, AR) for t in [v.DISCLAIMER, v.CAPABILITIES, v.RESET, v.NO_BRAND, v.NOTED, v.NO_CAR, *v.QUESTIONS.values(), *v.EQ["SUPPORT"].values(),
                                       *(x for x in v.EQ.values() if isinstance(x, str)), v.unknown(), v.thanks(), v.greeting()]]
check("no French sentence in the fixed texts", not any(map(french_left, fixed)), [(french_left(t), t[:80]) for t in fixed if french_left(t)][:4])
arabic = [t for t in fixed[len(fixed) // 2:] if len(re.findall(r"[\u0600-\u06ff]", t)) < 0.5 * len(re.findall(r"[^\W\d_]", t))]
check("the Arabic texts are in Arabic script", not arabic, arabic[:3])

# ---------------------------------------------------------------------------------------------- 2. conversations
print("Language of the answer")
for text, before, expected in [
    ("wach nchriha ?", "fr", "darija"), ("شحال تسوى؟", "fr", "darija_ar"), ("logan wla sandero 2018 ?", "fr", "darija"), ("ana m9ele9 bzaf", "fr", "darija"),
    ("nta ma fahem walo", "fr", "darija"), ("2016", "darija", "darija"), ("120000 km", "darija_ar", "darija_ar"), ("golf 7", "darija", "darija"),
    ("Combien vaut une Clio 4 2017 ?", "darija", "fr"), ("merci", "darija", "fr"), ("Peugeot 208 2019, 95k km", "fr", "fr"), ("budget 3 mois", "fr", "fr"),
    ("Golf 7 2016, 180 000 km à 150 000 DH, bon prix ?", "fr", "fr"), ("je cherche une C3 ou une i10", "fr", "fr"), ("SUV 7 places", "fr", "fr")]:
    got = reply_language(text, before)
    check(f"{text!r} after {before} -> {expected}", got == expected, got)


def talk(messages, darija=True):
    sid, out = None, []
    for m in messages:
        out.append(bot.handle(m, sid, darija=darija)); sid = out[-1]["session_id"]
    return out


print("Conversations")
r = talk(["l9it golf 7 2016 b 15 mlyon", "180000 km", "w chhal katn9ss f l3am ?", "fin nchriha rkhissa ?", "logan wla sandero ?", "choukran"])
check("listing in Latin Darija, the question too", "lkilometrage" in r[0]["reply"] and "CHRIHA" in r[1]["reply"] and "159 300 DH" in r[1]["reply"], r[1]["reply"][:90])
check("all the answers stay in Darija", all(x["reply_language"] == "darija" and not french_left(x["reply"]) for x in r), [french_left(x["reply"]) for x in r])
r = talk(["لقيت غولف 7 2016 ب 15 مليون", "180000", "شحال كتنقص فالعام؟", "علاش الأوتوماتيك غالية؟", "شكرا"])
check("the same in Arabic script", "159\u00a0300 درهم" in r[1]["reply"] and all(x["reply_language"] == "darija_ar" and not french_left(x["reply"]) for x in r), r[1]["reply"][:90])
r = talk(["bghit tomobil l l3ayla", "12 mlyon", "Combien vaut une Clio 2018 ?"])
check("back to French when the user writes French", r[1]["reply_language"] == "darija" and r[2]["reply_language"] == "fr" and "kilométrage" in r[2]["reply"], r[2]["reply"][:90])
r = talk(["l9it golf 7 2016 b 15 mlyon, 180 alf km, wach nchriha ?"], darija=False)
check("switch off: the answer is in French", "ACHETER" in r[0]["reply"] and r[0]["reply_language"] == "fr", r[0]["reply"][:90])
FEELINGS = {"frustration": ("nta ma fahem walo", "ما فاهم والو"), "scam": ("khayef ytnsab 3liya", "خايف يتنصب عليا"), "worry": ("ana m9ele9 bzaf", "انا مقلق بزاف"),
            "money_stress": ("ma3ndich bzaf d lflous", "الفلوس قلال عندي"), "sadness": ("ana mqhour bzaf", "انا مقهور"), "beginner": ("awel mra, ma kan3ref walo", "اول مره، ما كنعرف والو"),
            "confusion": ("ma fhamtch, chno ya3ni", "ما فهمتش"), "urgency": ("ana mzrob, deghya", "انا مزروب"), "joy": ("ana far7an bzaf", "انا فرحان")}
bad = []
for feeling, texts in FEELINGS.items():
    for text, lang in zip(texts, ("darija", "darija_ar")):
        for start in ([], ["l9it golf 7 2016 b 20 mlyon" if lang == "darija" else "لقيت غولف 7 2016 ب 20 مليون"]):
            x = talk(start + [text])[-1]
            if x["reply_language"] != lang or french_left(x["reply"]) or (x["emotion"] or {}).get("name") != feeling:
                bad.append((text, x["reply_language"], x["emotion"], french_left(x["reply"]), x["reply"][:90]))
check("9 feelings x 2 scripts, with and without a listing", not bad, bad[:3])
r = talk(["smiti Sara", "blabla xyz", "hmm zzz", "qsd fgh"])
check("name, then not understood several times", "Sara" in r[0]["reply"] and not any(french_left(x["reply"]) for x in r), [(x["reply_language"], x["reply"][:70]) for x in r])

print(f"\n{'DARIJA TESTS PASSED' if not failures else f'{failures} TEST(S) FAILED'}")
sys.exit(1 if failures else 0)
