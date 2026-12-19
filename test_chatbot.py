"""
test_chatbot.py — regression tests for the chatbot (run: python test_chatbot.py).

Each test is a real conversation. We check what the bot understood (task, slots) and what kind of
answer it gave. The first test is the real Darija conversation that failed during testing.
"""
import sys

from chatbot.entities import extract
from chatbot.manager import ConversationManager

bot = ConversationManager()
failures = 0


def check(name, condition, detail=""):
    global failures
    print(("  OK   " if condition else "  FAIL ") + name + (f"  -> {detail}" if not condition else ""))
    failures += not condition


def talk(messages):
    sid, out = None, []
    for m in messages:
        r = bot.handle(m, sid)
        sid = r["session_id"]
        out.append(r)
    return out


# ---------------------------------------------------------------- entity extraction
print("Entities")
cases = [
    ("bghit tomobil fi hodod 6 lmlyon", {"price": 60000}),
    ("6 l mlyon", {"price": 60000}),
    ("بغيت طوموبيل ب ستة المليون", {"price": 60000}),
    ("عندي 8 مليون", {"price": 80000}),
    ("عندي ٨ مليون", {"price": 80000}),                        # Arabic-Indic digit
    ("stta mlyon", {"price": 60000}),
    ("90 الف درهم", {"price": 90000}),
    ("1.2 مليون درهم", {"price": 1200000}),
    ("لوغان 2018 ب 9 مليون", {"brand": "Dacia", "model": "Logan", "year": 2018, "price": 90000}),
    ("داسيا داستر 2019 ديزل", {"brand": "Dacia", "model": "Duster", "fuel": "Diesel"}),
    ("كولف 7 2016 180 الف كيلومتر", {"model": "GOLF 7", "mileage_km": 180000}),
    ("golf 7 2016 b 15 mlyon", {"model": "GOLF 7", "price": 150000}),
    ("Peugeot 208 2020 à 150k", {"model": "208", "price": 150000}),
]
for text, expected in cases:
    e = extract(text, bot.catalog)
    got = {k: getattr(e, k) for k in expected}
    check(f"{text!r}", got == expected, f"got {got}")
for text in ["kima kant", "li bghiti", "اللي بغيتي", "n'importe laquelle", "كيفما كانت"]:
    check(f"any: {text!r}", extract(text, bot.catalog).any_value)

# ---------------------------------------------------------------- the conversation that failed
print("Conversation 1 (real failure): budget in Darija, then 'kima kant'")
r = talk(["bghit tomobil fi hodod 6 lmlyon"])
check("budget understood in one message", r[-1]["slots"].get("budget") == 60000, r[-1]["slots"])
check("answers with budget suggestions", r[-1]["result_type"] == "budget", r[-1]["reply"][:80])

print("Conversation 2: budget asked separately, answer '6 lmlyon'")
r = talk(["bghit nchri tomobil", "6 lmlyon"])
check("bot asked the budget first", "budget" in r[0]["reply"].lower(), r[0]["reply"][:80])
check("stays on budget task", r[1]["goal"] == "budget_search", r[1]["goal"])
check("gives suggestions", r[1]["result_type"] == "budget", r[1]["reply"][:80])

print("Conversation 3: bare '6' as answer to the budget question")
r = talk(["bghit nchri tomobil", "6"])
check("6 -> 60 000 DH", r[1]["slots"].get("budget") == 60000, r[1]["slots"])

print("Conversation 4: evaluation, user says 'kima kant' for the brand")
r = talk(["je veux évaluer une annonce", "kima kant"])
check("switches to budget task", r[1]["goal"] == "budget_search", r[1]["goal"])
check("asks for the budget", "budget" in r[1]["reply"].lower(), r[1]["reply"][:80])

print("Conversation 5: full Arabic-script listing")
r = talk(["لقيت لوغان 2018 ب 9 مليون، 120 الف كيلومتر، واش نشريها؟"])
check("evaluation done", r[-1]["result_type"] == "evaluation", (r[-1]["goal"], r[-1]["reply"][:80]))

print("Conversation 6: French still works")
r = talk(["Golf 7 2016, 180 000 km à 150 000 DH, bon prix ?"])
check("evaluation done", r[-1]["result_type"] == "evaluation", r[-1]["reply"][:80])

# ---------------------------------------------------------------- v2: smarter bot, new skills
print("Conversation 7: typos in car names")
r = talk(["dacai logan 2018 b 9 mlyon, 120000 km, wach nchriha ?"])
check("'dacai' understood as Dacia Logan", r[-1]["slots"].get("model") == "Logan", r[-1]["slots"])
check("evaluation done", r[-1]["result_type"] == "evaluation", r[-1]["reply"][:80])
e = extract("chhal tswa pugeot 208 2017", bot.catalog)
check("'pugeot' -> Peugeot", e.brand == "Peugeot" and e.model == "208", (e.brand, e.model))

print("Conversation 8: compare two cars in one message")
r = talk(["logan wla sandero ?"])
check("comparison done", r[-1]["result_type"] == "comparison", r[-1]["reply"][:80])

print("Conversation 9: compare step by step")
r = talk(["bghit n9arn jouj tomobilat", "duster", "tucson"])
check("asks for the cars", r[0]["result_type"] is None and "deux voitures" in r[0]["reply"], r[0]["reply"][:80])
check("asks for the 2nd car", "comparer la" in r[1]["reply"], r[1]["reply"][:80])
check("comparison done", r[2]["result_type"] == "comparison", r[2]["reply"][:80])

print("Conversation 10: compare with the car we are talking about")
r = talk(["combien vaut une Peugeot 208 2017 ?", "et par rapport à une polo ?"])
check("comparison 208 vs Polo", r[-1]["result_type"] == "comparison" and "Polo" in r[-1]["reply"], r[-1]["reply"][:80])

print("Conversation 11: memory across skills (listing -> depreciation -> best city)")
r = talk(["golf 7 2016 b 15 mlyon", "120000 km", "wach katn9ss bzaf f taman ?", "w fin nchriha rkhissa ?"])
check("evaluation", r[1]["result_type"] == "evaluation", r[1]["reply"][:80])
check("depreciation of the same Golf 7", r[2]["result_type"] == "depreciation" and "Golf 7" in r[2]["reply"], r[2]["reply"][:80])
check("best city of the same Golf 7", r[3]["result_type"] == "cities" and "Golf 7" in r[3]["reply"], r[3]["reply"][:80])

print("Conversation 12: budget + usage (family car)")
r = talk(["bghit tomobil l l3ayla b 12 mlyon"])
check("usage = famille", r[-1]["slots"].get("usage") == "famille", r[-1]["slots"])
check("budget answer mentions family", "familiale" in r[-1]["reply"], r[-1]["reply"][:120])

print("Conversation 13: Arabic script depreciation")
r = talk(["شحال كتنقص لوغان فالعام؟"])
check("depreciation done", r[-1]["result_type"] == "depreciation", r[-1]["reply"][:80])

# ---------------------------------------------------------------- v3: emotional intelligence
import pandas as pd
from chatbot.emotions import detect_emotion

print("Emotion detector on emotions_test.csv (incl. neutral sentences = no false alarm)")
emo = pd.read_csv("emotions_test.csv", encoding="utf-8")
pred = [detect_emotion(t).name or "none" for t in emo["text"]]
acc = (pd.Series(pred) == emo["emotion"]).mean()
check(f"emotion accuracy >= 90 % ({acc:.0%} on {len(emo)} sentences)", acc >= 0.9)
emo2 = pd.read_csv("emotions_test_v2.csv", encoding="utf-8")       # new phrasings, never used to build anything
acc2 = (pd.Series([detect_emotion(t).name or "none" for t in emo2["text"]]) == emo2["emotion"]).mean()
check(f"hybrid emotion accuracy on new phrasings >= 75 % ({acc2:.0%} on {len(emo2)})", acc2 >= 0.75)

print("Conversation 14: name + worried first-time buyer")
r = talk(["salam, smiti Sara", "ana m9ele9 bzaf, awel mra nchri tomobil"])
check("remembers the name", "Sara" in r[0]["reply"] and "Sara" in r[1]["reply"], r[1]["reply"][:80])
check("reassures in Darija", "t9le9ch" in r[1]["reply"], r[1]["reply"][:80])
check("gives first-purchase steps", "premier achat" in r[1]["reply"], r[1]["reply"][:120])

print("Conversation 15: fear of scam + listing")
r = talk(["khayef ytnsab 3liya, l9it logan 2018 b 6 mlyon 120000 km"])
check("still evaluates the listing", r[-1]["result_type"] == "evaluation", r[-1]["reply"][:80])
check("anti-scam checklist", "arnaques" in r[-1]["reply"] and "l3arboun" in r[-1]["reply"], r[-1]["reply"][:80])
check("disclaimer stays last", r[-1]["reply"].rstrip().endswith("papiers.*"), r[-1]["reply"][-80:])

print("Conversation 16: excited user, overpriced car -> honest but gentle")
r = talk(["génial !! j'ai trouvé une Golf 7 2015 à 250 000 dh, 200000 km, je l'achète ?"])
check("decision unchanged (don't buy)", r[-1]["result"]["decision"] == "Ne pas acheter")
check("gentle bad news", "honnête" in r[-1]["reply"] and "découragez" in r[-1]["reply"], r[-1]["reply"][:80])

print("Conversation 17: negotiation coach")
r = talk(["Dacia Logan 2018, 120000 km, 105000 dh, bon prix ?"])
if r[-1]["result"]["decision"] == "Négocier":
    check("negotiation plan given", "Première offre" in r[-1]["reply"], r[-1]["reply"][:80])
    check("first offer below asking price", "Nkhalsek" in r[-1]["reply"])
else:
    check("decision is Négocier (test setup)", False, r[-1]["result"]["decision"])

print("Conversation 18: frustration, then repeated misunderstanding")
bot.use_llm = False            # deterministic: tests our own rules, not the LLM's guesses
r = talk(["chhal tswa", "nta ma fahem walo", "blabla", "hmmm"])
bot.use_llm = True
check("apologises and repeats the question", any(w in r[1]["reply"] for w in ("sahla", "chwiya")) and "marque" in r[1]["reply"], r[1]["reply"][:80])
check("after 2 misunderstandings: examples to copy", "copiez" in r[3]["reply"], r[3]["reply"][:80])

print("Conversation 19: tight budget said with feelings")
r = talk(["ma3ndich bzaf dyal flous"])
check("goes to budget search", r[-1]["goal"] == "budget_search", r[-1]["goal"])
check("no invented car", not r[-1]["slots"].get("model"), r[-1]["slots"])

print("Conversation 20: switch to a car of another brand, without saying the brand")
r = talk(["golf 7 2016 b 15 mlyon, 180000 km, wach nchriha ?", "شحال تسوى لوغان 2017؟"])
check("understands Logan, not the old Golf", r[-1]["slots"].get("model") == "Logan" and r[-1]["slots"].get("brand") == "Dacia", r[-1]["slots"])
check("forgets the Golf's mileage and price", not r[-1]["slots"].get("mileage_km") and not r[-1]["slots"].get("price"), r[-1]["slots"])
r = talk(["Peugeot 208 2017, 100000 km, 110000 dh, bon prix ?", "et une 308 ?"])
check("a model of the same brand still works", r[-1]["slots"].get("model") == "308" and r[-1]["slots"].get("brand") == "Peugeot", r[-1]["slots"])
r = talk(["golf 7 2016 b 15 mlyon, 180000 km", "clio 2018 wach mzyana ?"])
check("does not reuse the Golf's price for the Clio", r[-1]["slots"].get("price") != 150000 and r[-1]["result_type"] != "evaluation", (r[-1]["slots"], r[-1]["result_type"]))

print(f"\n{'ALL TESTS PASSED' if not failures else f'{failures} TEST(S) FAILED'}")
sys.exit(1 if failures else 0)
