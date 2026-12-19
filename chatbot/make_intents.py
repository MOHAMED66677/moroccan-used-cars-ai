"""
make_intents.py — creates the first version of intents.csv (run once).

After that, intents.csv is the file you edit: add a line "sentence,intent,lang" and
re-train with:   python train_intents.py

Sentences come from two sources:
  * hand-written sentences (French + Darija in Latin letters)
  * templates with {car}, {year}, {price}, {km}, {budget} filled with random real values,
    so the classifier sees many different cars and numbers.

It also writes intents_test_manual.csv: hand-written sentences that are NOT in the
training file, to test the classifier honestly on new phrasings.
"""
import csv
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from more_intents import AR_CARS, AR_MONEY, AR_TEMPLATES, MORE, MORE_CARS, TEMPLATES  # noqa: E402  (data v4)

random.seed(42)
ROOT = Path(__file__).resolve().parent.parent

CARS = ["Dacia Logan", "Clio 4", "Golf 7", "Peugeot 208", "Hyundai Accent", "Duster", "Fiat Palio", "Kia Picanto",
        "Renault Kangoo", "Mercedes Classe C", "Touareg", "Tucson", "Seat Ibiza", "Citroen C3", "Ford Focus",
        "Toyota Corolla", "Peugeot 308", "Audi A3", "BMW Serie 3", "Skoda Octavia", "Dokker", "Sandero", "Polo",
        "Megane", "Range Rover Evoque", "Kia Sportage", "Opel Corsa", "Fiat Uno", "Peugeot 3008", "Passat"]
YEARS = list(range(2005, 2024))
PRICES = ["85000 dh", "120 000 dh", "95k", "150000", "65 alf", "70 alf dh", "8 mlyon", "130000 dhs", "210 000 DH",
          "45000 dh", "99 000 MAD", "180k dh", "12 mlyoun", "300 000 dh", "60000 dirhams"]
KMS = ["120000 km", "180 000 km", "95k km", "250000 km", "60 alf km", "140 000 kilometres", "300000km", "75 000 km"]
BUDGETS = ["80000 dh", "100 000 dh", "60k", "150 alf", "8 mlyon", "200000 dh", "50 000 dirhams", "120k", "10 melyoun",
           "70 alf", "250 000 MAD", "90000"]


def fill(t):
    car, car2 = random.sample(CARS, 2)                  # two DIFFERENT cars for the comparisons
    return t.format(car=car, car2=car2, year=random.choice(YEARS), price=random.choice(PRICES),
                    km=random.choice(KMS), budget=random.choice(BUDGETS))


# ----------------------------------------------------------------------------------------------
# Hand-written sentences (fr = French, da = Darija in Latin letters, mix = both)
# ----------------------------------------------------------------------------------------------
GREETING = [
    ("bonjour", "fr"), ("salut", "fr"), ("bonsoir", "fr"), ("coucou", "fr"), ("hello", "fr"), ("hey", "fr"),
    ("bonjour, comment ça va ?", "fr"), ("salut, ça va ?", "fr"), ("bonjour à toi", "fr"), ("rebonjour", "fr"),
    ("bonjour je suis nouveau ici", "fr"), ("hello le bot", "fr"), ("bonjour monsieur", "fr"),
    ("bonjour, tu es là ?", "fr"), ("salut, il y a quelqu'un ?", "fr"), ("bonjour qui es-tu ?", "fr"),
    ("bonjour, tu peux m'aider ?", "fr"), ("salut, que peux-tu faire ?", "fr"), ("bonjour conseiller", "fr"),
    ("yo", "fr"), ("bjr", "fr"), ("slt", "fr"), ("bonsoir à vous", "fr"),
    ("salam", "da"), ("slm", "da"), ("salam alikoum", "da"), ("salam 3alikom", "da"), ("assalamu alaykum", "da"),
    ("ahlan", "da"), ("ahlan wa sahlan", "da"), ("labas ?", "da"), ("labas 3lik ?", "da"), ("salam labas", "da"),
    ("salam khoya", "da"), ("salam a sahbi", "da"), ("salam chno katdir ?", "da"), ("mrhba", "da"),
    ("salam, wach kayn chi wahed ?", "da"), ("ahlan khouya", "da"), ("sbah lkhir", "da"), ("msa lkhir", "da"),
    ("salam, chkoun nta ?", "da"), ("salam kidayr", "da"), ("cc", "fr"), ("salam cv", "mix"),
    ("salut chno t9der dir ?", "mix"),
]

THANKS = [
    ("merci", "fr"), ("merci beaucoup", "fr"), ("merci bien", "fr"), ("mrc", "fr"), ("merci pour ton aide", "fr"),
    ("merci c'est très clair", "fr"), ("super merci", "fr"), ("top, merci", "fr"), ("parfait merci", "fr"),
    ("génial merci beaucoup", "fr"), ("je te remercie", "fr"), ("merci infiniment", "fr"), ("ok merci", "fr"),
    ("d'accord merci", "fr"), ("merci pour les conseils", "fr"), ("c'est gentil merci", "fr"), ("thanks", "fr"),
    ("merci, au revoir", "fr"), ("merci beaucoup pour l'estimation", "fr"), ("merci ça m'aide beaucoup", "fr"),
    ("cool merci", "fr"), ("nickel merci", "fr"), ("merci bcp", "fr"), ("au revoir", "fr"), ("bye", "fr"),
    ("à bientôt", "fr"), ("bonne journée, merci", "fr"),
    ("choukran", "da"), ("chokran", "da"), ("chokran bzaf", "da"), ("choukran bezzaf", "da"),
    ("baraka lahu fik", "da"), ("lah ykhalik", "da"), ("lah yjazik bikhir", "da"), ("tbarkellah 3lik", "da"),
    ("choukran khoya", "da"), ("mzyan choukran", "da"), ("safi choukran", "da"), ("bslama", "da"),
    ("lah yhfdek", "da"), ("chokran a sahbi", "da"), ("merci bzaf", "mix"), ("merci khoya", "mix"),
    ("ok choukran", "mix"),
]

EXPLAIN = [
    ("qu'est-ce qui influence le prix d'une voiture ?", "fr"), ("quels sont les facteurs du prix ?", "fr"),
    ("comment tu calcules le prix ?", "fr"), ("comment fonctionne ton estimation ?", "fr"),
    ("pourquoi ce prix ?", "fr"), ("pourquoi le prix est si bas ?", "fr"), ("pourquoi le prix est si élevé ?", "fr"),
    ("explique moi ton calcul", "fr"), ("sur quoi tu te bases ?", "fr"), ("d'où viennent tes données ?", "fr"),
    ("est-ce que le kilométrage compte beaucoup ?", "fr"), ("est-ce que la ville change le prix ?", "fr"),
    ("l'âge de la voiture est important ?", "fr"), ("quel est le facteur le plus important ?", "fr"),
    ("comment marche ton modèle ?", "fr"), ("ton modèle est fiable ?", "fr"), ("quelle est la précision ?", "fr"),
    ("une boîte automatique coûte plus cher ?", "fr"), ("le diesel est plus cher que l'essence ?", "fr"),
    ("combien une voiture perd de valeur par an ?", "fr"), ("pourquoi les voitures anciennes sont moins chères ?", "fr"),
    ("c'est quoi le machine learning que tu utilises ?", "fr"), ("tu utilises quel algorithme ?", "fr"),
    ("explique les critères", "fr"), ("quels critères font baisser le prix ?", "fr"),
    ("comment tu sais si c'est une bonne affaire ?", "fr"), ("quelle est ta marge d'erreur ?", "fr"),
    ("explique-moi pourquoi", "fr"), ("tu peux expliquer ta réponse ?", "fr"),
    ("chno li kaybdel taman dyal tomobil ?", "da"), ("kifach kat7seb taman ?", "da"), ("3lach had taman ?", "da"),
    ("3lach ghalya bzaf ?", "da"), ("3lach rkhisa ?", "da"), ("wach l kilometrage kaybdel taman ?", "da"),
    ("wach lmdina katbdel taman ?", "da"), ("chno homa l3awamil dyal taman ?", "da"), ("kifach khddam lmodel dyalk ?", "da"),
    ("wach nta mdi9 ?", "da"), ("mnin jibti had data ?", "da"), ("chrah lia kifach", "da"),
    ("3lach tomobil l9dima rkhisa ?", "da"), ("wach automatique ghalya kter ?", "da"), ("fhmni 3lach", "da"),
    ("kifach t3ref ila kant affaire mzyana ?", "da"), ("explique lia 3lach", "mix"),
]

UNKNOWN = [
    ("quel temps fait-il demain ?", "fr"), ("raconte moi une blague", "fr"), ("qui a gagné le match hier ?", "fr"),
    ("aide moi pour mon devoir de maths", "fr"), ("quelle est la capitale de la France ?", "fr"),
    ("tu aimes la musique ?", "fr"), ("comment faire un tajine ?", "fr"), ("je veux réserver un hôtel", "fr"),
    ("quel est le prix d'un iphone ?", "fr"), ("je veux acheter un appartement à Rabat", "fr"),
    ("comment apprendre python ?", "fr"), ("tu es un humain ?", "fr"), ("quelle heure est-il ?", "fr"),
    ("je cherche du travail", "fr"), ("recommande moi un film", "fr"), ("parle moi de toi", "fr"),
    ("combien coûte un billet d'avion pour Paris ?", "fr"), ("je veux louer une moto", "fr"),
    ("comment réparer mon ordinateur ?", "fr"), ("blabla", "fr"), ("asdfgh", "fr"), ("ok", "fr"), ("hmm", "fr"),
    ("quel est le meilleur restaurant à Marrakech ?", "fr"), ("écris moi un poème", "fr"),
    ("le Raja ou le Wydad ?", "fr"), ("comment obtenir un visa ?", "fr"), ("traduis ce texte en anglais", "fr"),
    ("je m'ennuie", "fr"), ("quelle est la date aujourd'hui ?", "fr"), ("combien font 2 + 2 ?", "fr"),
    ("je veux vendre mon téléphone", "fr"), ("où se trouve la gare ?", "fr"), ("tu connais chatgpt ?", "fr"),
    ("chno lkhbar dyal lmatch ?", "da"), ("3tini nokta", "da"), ("kifach ndir tajine ?", "da"),
    ("fin kayn chi café mzyan ?", "da"), ("bghit nchri dar f casa", "da"), ("chhal taman dyal iphone ?", "da"),
    ("bghit nkhdem", "da"), ("wach ghadi tchta lyoum ?", "da"), ("chno smitk ?", "da"), ("3awni f devoir", "da"),
    ("bghit nsafar l spania", "da"), ("chkoun rbe7 lmatch ?", "da"), ("ana mklkh", "da"), ("chhal f sa3a ?", "da"),
    ("bghit nkri appartement", "da"), ("wach kat3ref tghanni ?", "da"),
]

# Templates for the 3 task intents (filled several times with random cars/numbers)
BUDGET_T = [
    ("j'ai un budget de {budget}, quelle voiture acheter ?", "fr"), ("quelle voiture pour {budget} ?", "fr"),
    ("je cherche une voiture à moins de {budget}", "fr"), ("que puis-je acheter avec {budget} ?", "fr"),
    ("budget {budget}, tu me conseilles quoi ?", "fr"), ("je veux une voiture d'occasion, j'ai {budget}", "fr"),
    ("quelles voitures sont dans mon budget de {budget} ?", "fr"), ("voiture diesel pas chère pour {budget}", "fr"),
    ("je veux une automatique avec {budget}", "fr"), ("quelle est la meilleure voiture pour {budget} ?", "fr"),
    ("j'ai {budget}, je veux une voiture familiale", "fr"), ("avec {budget} je peux avoir quoi comme voiture ?", "fr"),
    ("cherche voiture budget max {budget}", "fr"), ("propose moi des voitures autour de {budget}", "fr"),
    ("quelle voiture récente pour {budget} ?", "fr"), ("je voudrais acheter ma première voiture avec {budget}", "fr"),
    ("bghit tomobil b {budget}", "da"), ("bghit nchri tomobil b {budget}", "da"), ("chno nchri b {budget} ?", "da"),
    ("3andi {budget}, chno tnse7ni nchri ?", "da"), ("chno kayn f {budget} ?", "da"),
    ("bghit chi tomobil diesel b {budget}", "da"), ("chi tomobil mzyana b {budget}", "da"),
    ("3andi ghir {budget}, chno ndir ?", "da"), ("bghit tonobil automatique b {budget}", "da"),
    ("salam bghit nchri tomobil b {budget}", "da"), ("wach kayna chi tomobil b {budget} ?", "da"),
    ("budget dyali {budget}, chno nakhod ?", "da"), ("bghit voiture b {budget}", "mix"),
    ("chno l voiture li tsla7 b {budget} ?", "mix"),
]
BUDGET_EXTRA = [  # no number: the bot will ask the budget
    ("je cherche une voiture d'occasion", "fr"), ("aide moi à choisir une voiture", "fr"),
    ("quelle voiture acheter ?", "fr"), ("je veux acheter une voiture, tu me conseilles quoi ?", "fr"),
    ("quelle voiture correspond à mon budget ?", "fr"), ("bghit nchri tomobil", "da"),
    ("chno tnse7ni nchri ?", "da"), ("bghit tomobil mosta3mla", "da"), ("3awni nkhtar tomobil", "da"),
    ("chi tomobil rkhisa ?", "da"),
]

EVAL_T = [
    ("{car} {year} à {price}, c'est un bon prix ?", "fr"), ("est-ce que {price} pour une {car} {year} c'est correct ?", "fr"),
    ("j'ai vu une {car} de {year} avec {km} à {price}, je l'achète ?", "fr"),
    ("une annonce {car} {year} {km} vendue {price}, bonne affaire ?", "fr"),
    ("le vendeur demande {price} pour sa {car} {year}, c'est trop cher ?", "fr"),
    ("{car} {year}, {km}, prix {price} : tu en penses quoi ?", "fr"), ("est-ce que je dois acheter cette voiture à {price} ?", "fr"),
    ("évalue cette annonce : {car} {year} {price}", "fr"), ("c'est une arnaque {price} pour une {car} ?", "fr"),
    ("ce prix est-il raisonnable : {price} ?", "fr"), ("on me propose une {car} à {price}, je négocie ?", "fr"),
    ("vaut-il la peine d'acheter une {car} {year} à {price} ?", "fr"), ("{car} {year} à {price}, trop cher ou pas ?", "fr"),
    ("vérifie cette annonce pour moi", "fr"), ("je veux savoir si cette offre est bonne", "fr"),
    ("{car} {year} b {price}, wach mzyan ?", "da"), ("wach {price} f {car} {year} ghalya ?", "da"),
    ("l9it {car} {year} b {price}, nchriha ?", "da"), ("wach nchri {car} b {price} ?", "da"),
    ("mol tomobil tlb {price} f {car} dyalo, wach m3a9oul ?", "da"), ("{car} {year} {km} b {price}, chno ban lik ?", "da"),
    ("wach had taman mzyan : {price} ?", "da"), ("wach had l'annonce mzyana ?", "da"), ("wach nchriha wla la ?", "da"),
    ("kaybi3ha b {price}, wach nchriha ?", "da"), ("{car} b {price}, wach affaire ?", "da"),
    ("wach {car} {year} b {price} ghalya ?", "da"), ("tla3 lia {price} f {car}, wach n9ss ?", "da"),
    ("{car} {year} à {price} wach mzyan ?", "mix"), ("bghit nchri {car} {year} b {price}, wach bon prix ?", "mix"),
]

PREDICT_T = [
    ("combien vaut une {car} {year} ?", "fr"), ("quel est le prix d'une {car} de {year} ?", "fr"),
    ("estime le prix de ma {car} {year}", "fr"), ("à combien je peux vendre ma {car} {year} {km} ?", "fr"),
    ("prix d'une {car} {year} avec {km} ?", "fr"), ("combien coûte une {car} {year} d'occasion ?", "fr"),
    ("donne moi le prix du marché pour une {car} {year}", "fr"), ("quelle est la valeur de ma voiture ?", "fr"),
    ("estimation pour {car} {year} {km}", "fr"), ("je veux connaître le prix de ma voiture", "fr"),
    ("combien je dois demander pour ma {car} ?", "fr"), ("le juste prix d'une {car} {year} ?", "fr"),
    ("quelle est la cote d'une {car} {year} ?", "fr"), ("estime ma voiture", "fr"), ("prix argus {car} {year}", "fr"),
    ("chhal taswa {car} {year} ?", "da"), ("chhal taman dyal {car} {year} ?", "da"), ("b chhal nbi3 {car} dyali ?", "da"),
    ("chhal kayswa {car} {year} {km} ?", "da"), ("ch7al taman {car} {year} ?", "da"), ("chhal tswa tomobil dyali ?", "da"),
    ("bghit n3ref taman dyal {car} {year}", "da"), ("b ch7al kayt3amlo {car} {year} ?", "da"),
    ("chhal ytlbo f {car} {year} ?", "da"), ("kifach nqiyem tomobil dyali ?", "da"), ("chhal ghadi tjib lia {car} ?", "da"),
    ("chhal taman l7a9i9i dyal {car} {year} ?", "da"), ("3tini taman dyal {car} {year}", "da"),
    ("chhal taswa {car} diesel {year} ?", "da"), ("prix {car} {year} chhal ?", "mix"),
]


# ----------------------------------------------------------------------------------------------
# Darija in ARABIC script (added after testing showed the bot did not understand it)
# ----------------------------------------------------------------------------------------------
AR = {
    "greeting": ["السلام عليكم", "سلام", "سلام لاباس", "سلام خويا", "اهلا", "مرحبا", "صباح الخير", "مسا الخير",
                 "سلام كيداير", "لاباس عليك؟", "سلام شكون نتا؟", "السلام، واش كاين شي واحد؟", "اهلا بيك",
                 "سلام عليكم خويا", "سلام شنو كدير؟"],
    "thanks": ["شكرا", "شكرا بزاف", "الله يخليك", "بارك الله فيك", "الله يجازيك بخير", "تبارك الله عليك",
               "شكرا خويا", "مزيان شكرا", "صافي شكرا", "بسلامة", "الله يحفظك", "شكرا على المساعدة",
               "يعطيك الصحة", "شكرا بزاف خويا", "ميرسي"],
    "explain_factors": ["شنو اللي كيبدل الثمن ديال الطوموبيل؟", "كيفاش كتحسب الثمن؟", "علاش هاد الثمن؟",
                        "علاش غالية بزاف؟", "علاش رخيصة؟", "واش الكيلومتراج كيبدل الثمن؟", "واش المدينة كتبدل الثمن؟",
                        "كيفاش خدام الموديل ديالك؟", "منين جبتي هاد المعلومات؟", "شرح ليا كيفاش",
                        "علاش الطوموبيلات القديمة رخيصة؟", "واش الاوتوماتيك غالية كثر؟", "فهمني علاش",
                        "واش نتا دقيق؟", "شنو هوما العوامل ديال الثمن؟"],
    "unknown": ["شنو الأخبار ديال الماتش؟", "عطيني نكتة", "كيفاش نطيب طاجين؟", "فين كاين شي قهوة مزيانة؟",
                "بغيت نشري دار فكازا", "شحال الثمن ديال ايفون؟", "بغيت نخدم", "واش غادي تشتا اليوم؟",
                "شنو سميتك؟", "عاوني فالدوفوار", "بغيت نسافر لسبانيا", "شكون ربح الماتش؟", "انا مقلق",
                "شحال فالساعة؟", "بغيت نكري أبارطما"],
    "budget_search": ["بغيت نشري طوموبيل ب 8 مليون", "بغيت طوموبيل فحدود ستة المليون", "عندي 10 مليون شنو نشري؟",
                      "شنو كاين ف 7 مليون؟", "بغيت شي طوموبيل ديزل ب 9 مليون", "عندي غير 6 مليون شنو ندير؟",
                      "بغيت طوموبيل اوتوماتيك ب 15 مليون", "شنو تنصحني نشري ب 12 مليون؟", "بغيت نشري طوموبيل",
                      "شنو تنصحني نشري؟", "بغيت طوموبيل مستعملة", "عاوني نختار طوموبيل", "شي طوموبيل رخيصة؟",
                      "البودجي ديالي 100 الف درهم شنو ناخد؟", "واش كاينة شي طوموبيل ب 80 الف درهم؟"],
    "evaluate_listing": ["لقيت لوغان 2018 ب 9 مليون، نشريها؟", "واش كولف 7 2016 ب 15 مليون غالية؟",
                         "مول الطوموبيل طلب 12 مليون فداستر 2017 واش معقول؟", "واش هاد الثمن مزيان؟",
                         "واش نشريها ولا لا؟", "كليو 2019 ب 11 مليون واش أفير؟", "واش هاد لانونص مزيانة؟",
                         "كيبيعها ب 13 مليون واش نشريها؟", "بولو 2015 ب 9 مليون و 150 الف كيلومتر واش مزيان؟",
                         "طلع ليا 16 مليون فتوسان 2018 واش نقص؟", "بيجو 208 2020 ب 15 مليون واش غالية؟",
                         "لقيت سانديرو 2016 ب 7 مليون شنو بان ليك؟", "واش ثمن 10 مليون فاكسنت 2017 مزيان؟",
                         "ب 14 مليون كيبيع كولف 6 واش معقول؟", "شوف ليا هاد الطوموبيل واش الثمن مزيان"],
    "predict_price": ["شحال تسوى لوغان 2018؟", "شحال الثمن ديال كولف 7 2016؟", "بشحال نبيع داستر ديالي؟",
                      "شحال كتسوى كليو 2017؟", "بغيت نعرف الثمن ديال توسان 2019", "شحال تسوى الطوموبيل ديالي؟",
                      "شحال الثمن الحقيقي ديال بولو 2015؟", "عطيني الثمن ديال سانديرو 2016", "شحال يطلبو فميغان 2014؟",
                      "بشحال كيتعاملو ف بيكانتو 2018؟", "كيفاش نقيم الطوموبيل ديالي؟", "شحال غادي تجيب ليا اكسنت؟",
                      "شحال تسوى باسات 2012 ديزل؟", "شحال الثمن ديال بيجو 208 2019؟", "قيم ليا الطوموبيل ديالي"],
}
DARIJA_LATIN_EXTRA = {
    "budget_search": ["bghit tomobil fi hodod 6 lmlyon", "chi tomobil f hodod 8 mlyon", "3andi tqriban 10 mlyon",
                      "bghit tomobil b chi 7 mlyon", "fi hodod 100 alf dh chno kayn ?", "budget dyali 6 lmlyon",
                      "bghit nchri tomobil walakin 3andi ghir 5 mlyon", "chno ymken nchri b 9 lmlyon ?"],
}


def expand(templates, n_variants):
    """Fill each template n times; keep unique sentences."""
    rows = []
    for t, lang in templates:
        for _ in range(n_variants if "{" in t else 1):
            rows.append((fill(t), lang))
    return list(dict.fromkeys(rows))   # remove duplicates, keep order


# ----------------------------------------------------------------------------------------------
# New skills (v2): compare two cars, depreciation, best city. Templates + Arabic script.
# ----------------------------------------------------------------------------------------------
COMPARE_T = [
    ("{car} ou {car2} ?", "fr"), ("{car} ou {car2}, laquelle choisir ?", "fr"), ("{car} vs {car2}", "fr"),
    ("compare {car} et {car2}", "fr"), ("comparer {car} avec {car2} {year}", "fr"),
    ("quelle est la meilleure entre {car} et {car2} ?", "fr"), ("{car} {year} ou {car2} {year}, tu conseilles quoi ?", "fr"),
    ("je hésite entre {car} et {car2}", "fr"), ("mieux vaut {car} ou {car2} ?", "fr"),
    ("différence entre {car} et {car2} ?", "fr"), ("{car} contre {car2}, laquelle garde sa valeur ?", "fr"),
    ("{car} wla {car2} ?", "da"), ("chkon hsen {car} wla {car2} ?", "da"), ("{car} wla {car2}, chno nakhod ?", "da"),
    ("9arn liya {car} m3a {car2}", "da"), ("ana mhyer bin {car} w {car2}", "da"), ("ach ahsan {car} ola {car2} {year} ?", "da"),
    ("chno lfar9 bin {car} w {car2} ?", "da"), ("wach {car} hsen men {car2} ?", "da"), ("{car} ola {car2} chkoun mzyana ?", "da"),
    ("bghit n9arn {car} m3a {car2}", "mix"), ("compare liya {car} w {car2}", "mix"),
]
COMPARE_EXTRA = [
    ("compare deux voitures", "fr"), ("je veux comparer deux voitures", "fr"), ("tu peux comparer des modèles ?", "fr"),
    ("laquelle est la meilleure ?", "fr"), ("aide moi à choisir entre deux voitures", "fr"), ("comparaison de voitures", "fr"),
    ("bghit n9arn jouj tomobilat", "da"), ("9arn liya jouj tonobilat", "da"), ("chkoun fihoum hsen ?", "da"),
    ("mhyer bin jouj tomobilat", "da"), ("wach t9der t9arn bin tomobilat ?", "da"), ("ach men wahda hsen ?", "da"),
]
DEPRECIATION_T = [
    ("combien perd une {car} par an ?", "fr"), ("la {car} perd de la valeur vite ?", "fr"), ("décote de la {car}", "fr"),
    ("quelle est la décote d'une {car} ?", "fr"), ("ma {car} {year} vaudra combien dans 3 ans ?", "fr"),
    ("est-ce que la {car} garde sa valeur ?", "fr"), ("la {car} se revend bien ?", "fr"),
    ("combien je perds si j'achète une {car} et je la revends dans 3 ans ?", "fr"), ("dépréciation {car}", "fr"),
    ("la valeur de la {car} baisse de combien chaque année ?", "fr"),
    ("chhal katn9ss {car} f l3am ?", "da"), ("wach {car} katn9ss bzaf f taman ?", "da"), ("{car} katb9a 3la taman dyalha ?", "da"),
    ("ila chrit {car} {year} b chhal nbi3ha mn ba3d 3 snin ?", "da"), ("ch7al katkhser {car} kol 3am ?", "da"),
    ("wach {car} katbi3 mzyan mn ba3d ?", "da"), ("{car} kathbet f taman wla la ?", "da"),
    ("chhal ghatswa {car} dyali mn hna 3 snin ?", "da"), ("wach {car} katkhser bzaf ?", "da"),
]
DEPRECIATION_EXTRA = [
    ("quelles voitures perdent le moins de valeur ?", "fr"), ("comment calculer la décote d'une voiture ?", "fr"),
    ("une voiture perd combien par an en moyenne ?", "fr"), ("la décote", "fr"), ("valeur de revente", "fr"),
    ("chhal katn9ss tomobil f l3am ?", "da"), ("tomobil katn9ss bzaf f taman ?", "da"), ("ch7al katkhser tonobil kol 3am ?", "da"),
    ("wach tomobil dyali ghat9ss f taman ?", "da"), ("taman dyal l3awda", "da"),
]
CITY_T = [
    ("dans quelle ville acheter une {car} ?", "fr"), ("où acheter une {car} moins chère ?", "fr"),
    ("quelle ville est la moins chère pour une {car} {year} ?", "fr"), ("prix de la {car} selon la ville", "fr"),
    ("la {car} est moins chère à Casablanca ou à Tanger ?", "fr"), ("meilleure ville pour acheter une {car}", "fr"),
    ("où trouver le plus d'annonces de {car} ?", "fr"), ("la {car} est plus chère dans quelle ville ?", "fr"),
    ("fin nchri {car} rkhissa ?", "da"), ("f ina mdina {car} rkhisa ?", "da"), ("fin kayna {car} b taman mzyan ?", "da"),
    ("wach {car} rkhissa f tanja wla f casa ?", "da"), ("ina mdina fiha {car} rkhas ?", "da"),
    ("fin nl9a {car} {year} rkhissa ?", "da"), ("ach mn blad fiha {car} rkhissa ?", "da"),
    ("fin kaynin bzaf dyal {car} ?", "da"), ("{car} fin katkon ghalya ?", "da"), ("ina mdina nmchi nchri fiha {car} ?", "da"),
]
CITY_EXTRA = [
    ("dans quelle ville les voitures sont moins chères ?", "fr"), ("quelle ville pour acheter une voiture ?", "fr"),
    ("les prix changent selon la ville ?", "fr"), ("où acheter une voiture d'occasion au Maroc ?", "fr"),
    ("fin nchri tomobil rkhissa ?", "da"), ("ina mdina tomobilat fiha rkhas ?", "da"), ("fin kaynin tonobilat rkhas ?", "da"),
    ("wach f tanja tomobilat rkhas ?", "da"), ("fin nmchi nchri tomobil ?", "da"), ("ach mn mdina fiha taman mzyan ?", "da"),
]
AR_V2 = {
    "compare_cars": ["لوغان ولا سانديرو؟", "شكون حسن غولف 7 ولا كليو 4؟", "قارن ليا بين داستر و توسان", "انا محير بين بولو و 208",
                     "شنو الفرق بين بيكانتو و i10؟", "واش لوغان حسن من سانديرو؟", "بغيت نقارن جوج طوموبيلات",
                     "اش احسن كليو ولا 208؟", "شكون فيهم حسن؟", "مقارنة بين جوج طوموبيلات"],
    "depreciation": ["شحال كتنقص لوغان فالعام؟", "واش غولف كتخسر بزاف فالثمن؟", "شحال غاتسوى كليو ديالي من هنا 3 سنين؟",
                     "واش داستر كتبقى على الثمن ديالها؟", "شحال كتخسر الطوموبيل كل عام؟", "واش الطوموبيل كتنقص بزاف؟",
                     "كم تخسر السيارة من قيمتها كل سنة؟", "واش بيكانتو كتبيع مزيان من بعد؟", "الديكوط ديال توسان"],
    "best_city": ["فين نشري لوغان رخيصة؟", "فاينا مدينة داستر رخيصة؟", "واش كليو رخيصة فطنجة ولا فكازا؟",
                  "اينا مدينة فيها الطوموبيلات رخاص؟", "فين نلقى غولف 7 بثمن مزيان؟", "فين نمشي نشري طوموبيل؟",
                  "في أي مدينة السيارات أرخص؟", "فين كاينين بزاف ديال بيكانتو؟", "اش من مدينة فيها 208 رخيصة؟"],
    "budget_search": ["بغيت طوموبيل للعايلة ب 15 مليون", "طوموبيل صغيرة للمدينة ب 8 مليون", "بغيت 4x4 ب 20 مليون",
                      "طوموبيل اقتصادية ماكتاكلش المازوط", "اول طوموبيل ليا ب 6 مليون"],
}
USAGE_BUDGET = [
    ("je cherche une voiture familiale pour {budget}", "fr"), ("une citadine pour {budget}", "fr"),
    ("un SUV avec {budget}", "fr"), ("voiture économique qui consomme peu, budget {budget}", "fr"),
    ("première voiture pour un jeune conducteur, {budget}", "fr"), ("une voiture de luxe pour {budget} ?", "fr"),
    ("un 4x4 pour la montagne, j'ai {budget}", "fr"), ("voiture 7 places pour {budget}", "fr"),
    ("bghit tomobil l l3ayla b {budget}", "da"), ("tomobil sghira l lmdina b {budget}", "da"),
    ("bghit 4x4 b {budget}", "da"), ("tomobil ma katakolch lmazot b {budget}", "da"),
    ("awel tomobil liya, 3andi {budget}", "da"), ("bghit chi tomobil fakhma b {budget}", "da"),
    ("tomobil kbira l drari b {budget}", "da"), ("chi tomobil 9lila f lmazot b {budget}", "da"),
]

data = {
    "greeting": GREETING,
    "thanks": THANKS,
    "explain_factors": EXPLAIN,
    "unknown": UNKNOWN,
    "budget_search": expand(BUDGET_T, 2) + BUDGET_EXTRA,
    "evaluate_listing": expand(EVAL_T, 2),
    "predict_price": expand(PREDICT_T, 2),
    "compare_cars": expand(COMPARE_T, 2) + COMPARE_EXTRA,
    "depreciation": expand(DEPRECIATION_T, 2) + DEPRECIATION_EXTRA,
    "best_city": expand(CITY_T, 2) + CITY_EXTRA,
}
data["budget_search"] += expand(USAGE_BUDGET, 1)
# v3 (emotional intelligence): a tight budget is said with feelings, not numbers
data["budget_search"] += [
    ("j'ai pas beaucoup d'argent", "fr"), ("je n'ai pas les moyens pour une voiture chère", "fr"),
    ("petit budget, je suis étudiant", "fr"), ("mon budget est serré", "fr"), ("je suis fauché mais il me faut une voiture", "fr"),
    ("une voiture pas chère svp, j'ai peu d'argent", "fr"),
    ("ma3ndich bzaf dyal flous", "da"), ("flous 9lal 3andi", "da"), ("ana m9tou3 walakin khassni tomobil", "da"),
    ("ghir hadchi li 3andi, chno nchri ?", "da"), ("budget sghir bzaf", "da"), ("ma kafinich lflous l tomobil ghalya", "da"),
    ("الفلوس قلال عندي", "ar"), ("ماعنديش بزاف ديال الفلوس", "ar"), ("انا مقطوع ولكن خاصني طوموبيل", "ar"),
]
for intent, sentences in AR_V2.items():
    data[intent] = data[intent] + [(x, "ar") for x in sentences]

for intent, sentences in AR.items():
    data[intent] = data[intent] + [(x, "ar") for x in sentences]          # "ar" = Darija in Arabic script
for intent, sentences in DARIJA_LATIN_EXTRA.items():
    data[intent] = data[intent] + [(x, "da") for x in sentences]

# ---- v4: natural chat-style sentences + many more car models (see more_intents.py) ----
def lang_of(x):
    return "ar" if re.search(r"[\u0600-\u06ff]", x) else "mix"


def fill_v4(t, arabic=False):
    cars = AR_CARS if arabic else MORE_CARS
    car, car2 = random.sample(cars, 2)
    return t.format(car=car, car2=car2, year=random.choice(YEARS), price=random.choice(PRICES), km=random.choice(KMS),
                    budget=random.choice(BUDGETS), money=random.choice(AR_MONEY))


for intent, sentences in MORE.items():
    data[intent] = data[intent] + [(x, lang_of(x)) for x in sentences]
for intent, templates in TEMPLATES.items():
    data[intent] = data[intent] + list(dict.fromkeys((fill_v4(t), "mix") for t in templates for _ in range(3)))
for intent, templates in AR_TEMPLATES.items():
    data[intent] = data[intent] + list(dict.fromkeys((fill_v4(t, True), "ar") for t in templates for _ in range(3)))

# never train on the held-out test sentences (honest evaluation)
held_out = set()
for name in ("intents_test_manual.csv", "intents_test_v2.csv"):
    if (ROOT / name).exists():
        with open(ROOT / name, encoding="utf-8") as f:
            held_out |= {row["text"].strip().lower() for row in csv.DictReader(f)}
for intent in data:
    data[intent] = [(x, l) for x, l in data[intent] if x.strip().lower() not in held_out]

with open(ROOT / "intents.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["text", "intent", "lang"])
    for intent, rows in data.items():
        for text, lang in rows:
            w.writerow([text, intent, lang])

# ----------------------------------------------------------------------------------------------
# Manual test set: new phrasings, never used for training (honest evaluation)
# ----------------------------------------------------------------------------------------------
MANUAL_TEST = [
    ("salam alaykoum, kidayrin ?", "greeting"), ("bonjour le conseiller auto", "greeting"), ("wa salam", "greeting"),
    ("bonsoir, j'ai besoin d'un conseil", "greeting"), ("ahlan sahbi", "greeting"),
    ("merci mille fois", "thanks"), ("lah ybarek fik khoya", "thanks"), ("super, merci pour tout", "thanks"),
    ("choukran 3la lmousa3ada", "thanks"), ("merci, c'est noté", "thanks"),
    ("qu'est-ce qui fait monter le prix ?", "explain_factors"), ("3lach lkilometrage mohim ?", "explain_factors"),
    ("comment ton IA estime le prix ?", "explain_factors"), ("la couleur change le prix ?", "explain_factors"),
    ("chno li kaynaqess taman ?", "explain_factors"),
    ("chno akhbar l9raya ?", "unknown"), ("donne moi une recette de couscous", "unknown"),
    ("je veux apprendre l'anglais", "unknown"), ("chkoun l president dyal france ?", "unknown"),
    ("joue de la musique", "unknown"),
    ("j'ai 90 000 dh, je prends quoi ?", "budget_search"), ("3andi 7 mlyon, chno nchri ?", "budget_search"),
    ("je veux une citadine pas chère, budget 60k", "budget_search"), ("bghit tomobil familiale b 15 mlyon", "budget_search"),
    ("propose une voiture fiable pour 110000 dh", "budget_search"),
    ("Dacia Logan 2017, 140000 km, 90000 dh, j'achète ?", "evaluate_listing"),
    ("wach golf 7 2015 b 16 mlyon ghalya ?", "evaluate_listing"),
    ("le gars veut 200 000 dh pour un tucson 2018, ça vaut le coup ?", "evaluate_listing"),
    ("l9it clio 4 2018 b 95 alf, nchriha ?", "evaluate_listing"), ("Peugeot 208 2020 à 150k, bon plan ?", "evaluate_listing"),
    ("combien je peux vendre ma polo 2012 ?", "predict_price"), ("chhal tswa duster 2019 ?", "predict_price"),
    ("valeur actuelle d'une Kia Picanto 2016 ?", "predict_price"), ("b ch7al nbi3 megane 2014 dyali ?", "predict_price"),
    ("quel prix pour une Audi A4 2015 ?", "predict_price"),
    # Arabic script (added with the Arabic training sentences, written differently from them)
    ("سلام عليكم، لاباس؟", "greeting"), ("الله يرحم الوالدين، شكرا", "thanks"),
    ("علاش هاد الطوموبيل غالية هكا؟", "explain_factors"), ("شنو الجو غدا فالرباط؟", "unknown"),
    ("عندي 9 مليون، شنو تنصحني؟", "budget_search"), ("لقيت داستر 2019 ب 14 مليون، واش نشريها؟", "evaluate_listing"),
    ("شحال تسوى بيكانتو 2017؟", "predict_price"),
    # v2: new skills (phrasings not in the training file)
    ("entre une Duster et une Tucson, tu prends laquelle ?", "compare_cars"), ("golf 7 ola passat, chno t9tare7 ?", "compare_cars"),
    ("polo ou ibiza 2017 ?", "compare_cars"), ("واش نشري كليو ولا لوغان؟", "compare_cars"),
    ("la Clio perd combien chaque année ?", "depreciation"), ("wach duster katkhser f taman ?", "depreciation"),
    ("ma Logan vaudra quoi dans trois ans ?", "depreciation"), ("شحال كتخسر غولف فالعام؟", "depreciation"),
    ("dans quelle ville la Logan coûte le moins ?", "best_city"), ("fin nchri picanto b rkhis ?", "best_city"),
    ("tucson rkhissa f marrakech wla casa ?", "best_city"), ("فين نشري داستر رخيصة؟", "best_city"),
    ("bghit tomobil l drari b 12 mlyon", "budget_search"), ("une petite voiture pour la ville, 70 000 dh", "budget_search"),
]
with open(ROOT / "intents_test_manual.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["text", "intent"])
    w.writerows(MANUAL_TEST)

for k, v in data.items():
    print(f"{k:<18} {len(v):>3} sentences")
print("manual test:", len(MANUAL_TEST))
