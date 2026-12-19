"""
Entity extraction with regular expressions + lists taken from the dataset.

Entities: brand, model, year, mileage_km, price (asking price or budget), fuel, gearbox, city.

Order matters:
  1. brand and model first (so "Golf 7" or "Peugeot 208" are not read as numbers),
  2. numbers WITH a unit: kilometres ("180 000 km") then money ("95k", "8 mlyon", "120 000 dh"),
  3. years (1980-2025),
  4. numbers WITHOUT a unit are kept in `bare_numbers`; the conversation manager decides
     what they mean (e.g. if the bot just asked for the year or the price).
Each found piece of text is "blanked" so it is not read twice.
"""
import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .text_utils import normalize, display_name

ROOT = Path(__file__).resolve().parent.parent
CLEAN_CSV = ROOT / "cars_clean.csv"
MAX_YEAR = 2025

# ------------------------------------------------------------------------------------------------
# Synonym lists (normalised: lower case, no accents)
# ------------------------------------------------------------------------------------------------
BRAND_ALIASES = {
    "Mercedes-Benz": ["mercedes", "mercedes benz", "merco", "mercedes-benz", "benz", "mersedes"],
    "Volkswagen": ["volkswagen", "vw", "volks", "volkswagan", "wolkswagen"],
    "Land Rover": ["land rover", "landrover", "range rover", "range"],
    "Peugeot": ["peugeot", "peugot", "pijo", "pejo"],
    "Renault": ["renault", "reno", "renaut"],
    "Hyundai": ["hyundai", "hyndai", "hyunday", "hundai"],
    "Citroen": ["citroen", "citroin"],
    "Toyota": ["toyota", "toyta"],
    "Mitsubishi": ["mitsubishi", "mitsu"],
    "Alfa Romeo": ["alfa romeo", "alfa"],
    "Chevrolet": ["chevrolet", "chevy"],
}
FUELS = {
    "Diesel": ["diesel", "gasoil", "gazoil", "mazot", "mazout", "dizel", "ديزل", "مازوت", "غازوال", "كازوال"],
    "Petrol": ["essence", "benzine", "lessence", "benzin", "sans plomb", "ليصانص", "بنزين", "اسانس", "ليسانس"],
    "Hybrid": ["hybride", "hybrid", "hybrida"],
    "Electric": ["electrique", "electric", "elictrique", "tesla electrique"],
    "LPG": ["gpl", "lpg"],
}
GEARBOXES = {
    "Automatic": ["automatique", "automatic", "auto", "bva", "otomatik", "automatik", "اوتوماتيك", "اوطوماتيك"],
    "Manual": ["manuelle", "manuel", "mecanique", "manual", "bvm", "3adia", "مانويل", "عاديه"],
}
CITY_ALIASES = {
    "Casablanca": ["casa", "casablanca", "dar lbida", "dar el beida"],
    "Marrakech": ["marrakech", "marrakesh", "mrakch", "kech"],
    "Tanger": ["tanger", "tanja", "tangier"],
    "Fès": ["fes", "fez", "fas"],
    "Meknès": ["meknes", "mknas"],
    "Salé": ["sale", "sla"],
    "Tétouan": ["tetouan", "titwan", "tetuan"],
    "El Jadida": ["el jadida", "jdida", "eljadida"],
    "Kénitra": ["kenitra", "9nitra"],
}
# Model names that are also common words: they need the brand in the same message
COMMON_WORDS = {"note", "up", "partner", "express", "jazz", "one", "fox", "ka", "go", "plus", "sport", "line",
                "prix", "van", "classe", "serie", "city", "cross", "first", "life", "grand", "nouvelle", "autre",
                "autres", "pick up", "space", "star", "sky", "ville", "rio", "soul", "leon"}

# Words that say "I don't know / skip this question" (Latin + Arabic script, already normalised)
SKIP_PATTERNS = r"(je (ne )?sais pas|j sais pas|sais pas|aucune idee|pas sur|ma3reftch|ma3rftch|ma3rfch|" \
                r"ma n3ref|man3ref|\bpasse\b|\bskip\b|machi mouhim|ma3lich|ماعرفتش|ما عرفتش|معرفتش|ما نعرف|منعرف)"
# Words that say "any / whatever you want" (e.g. answer to "which brand?")
ANY_PATTERNS = r"(kima kant|kifma kant|kif ma kant|li bghiti|lli bghiti|ay wa7da|ay wahda|ay haja|ay marka|" \
               r"n importe|peu importe|nimporte|ce que tu veux|comme tu veux|pas de preference|any|kolchi mzyan|" \
               r"machi mochkil|ma3ndi mochkil|كيفما كانت|كيف ما كانت|اللي بغيتي|لي بغيتي|اي وحده|اي حاجه|" \
               r"ما عندي مشكل|ماشي مشكل|ماعندي مشكل)"

# Words that are never typos of a car name (added to the words of intents.csv)
KNOWN_EXTRA = {"diesel", "essence", "manuelle", "automatique", "budget", "voiture", "tomobil", "tonobil", "prix",
               "ville", "famille", "combien", "chhal", "ch7al", "bghit", "mlyon", "mlyoun", "melyoun", "dirham",
               "dirhams", "kilometrage", "annee", "model", "modele", "marque", "compare", "comparer", "entre",
               "mieux", "hsan", "hssan", "ahsan", "wach", "wala", "ghalya", "rkhisa", "mazot", "lmazot", "salam",
               "merci", "golf", "polo", "logan", "clio", "kangoo", "accent", "tucson", "picanto",
               "flous", "flouss", "lflous", "floss", "drahem", "rkhis", "rkhissa", "ghali", "ghalia", "bayaa"}

# What the car is for (budget search filter). Patterns on the normalised text.
USAGES = {
    "famille": r"famil|3a2il|3ayl|l3ayla|drari|lwlad|7 places|sept places|monospace|grande voiture|kbira|"
               r"عائل|عايل|العايله|الدراري|الولاد|كبيره",
    "suv": r"\bsuv\b|4x4|4 x 4|tout[ -]terrain|piste|jbal|montagne|crossover|عالي|الجبل|4x4",
    "ville": r"citadine|petite voiture|sghira|sghi?ra|pour la ville|en ville|f lmdina|parking|صغير|فالمدينه",
    "economique": r"econom|consomm|kat9tasd|ma katakolch|ma tkolch|matakolch|9lil (l)?mazot|qlil|9lila f lmazot|"
                  r"pas cher a entretenir|اقتصاد|ماكتاكلش|ما كتاكلش|قليله",
    "luxe": r"luxe|luxueuse|premium|haut de gamme|prestige|fakhma|fkhama|فخم|فاخر",
    "premiere": r"premiere voiture|jeune conducteur|debutant|permis jdid|awel tomobil|awl tomobil|"
                r"اول طوموبيل|بيرمي جديد",
}

# Arabic-script words -> Latin words that the rest of the extractor already understands.
# (keys are normalised with normalize(): "ة" -> "ه", "أ" -> "ا")
ARABIC_WORDS = {
    # brands
    "داسيا": "dacia", "رونو": "renault", "بيجو": "peugeot", "فولكسفاكن": "volkswagen", "فولزفاكن": "volkswagen",
    "فولسفاكن": "volkswagen", "مرسيديس": "mercedes", "مرسديس": "mercedes", "تويوتا": "toyota", "هيونداي": "hyundai",
    "هونداي": "hyundai", "كيا": "kia", "فيات": "fiat", "فورد": "ford", "اودي": "audi", "سيتروين": "citroen",
    "بي ام": "bmw", "بيام": "bmw", "اوبل": "opel", "نيسان": "nissan", "سكودا": "skoda", "سيات": "seat",
    "رانج روفر": "range rover", "شيفروليه": "chevrolet",
    # popular models
    "لوغان": "logan", "لوكان": "logan", "سانديرو": "sandero", "داستر": "duster", "دوكر": "dokker",
    "كليو": "clio", "ميغان": "megane", "كونغو": "kangoo", "غولف": "golf", "كولف": "golf", "بولو": "polo",
    "توارك": "touareg", "تيغوان": "tiguan", "باسات": "passat", "اكسنت": "accent", "توسان": "tucson",
    "بيكانتو": "picanto", "سبورتاج": "sportage", "باليو": "palio", "بونتو": "punto", "كورولا": "corolla",
    "ياريس": "yaris", "فوكوس": "focus", "اوكتافيا": "octavia", "ايبيزا": "ibiza", "بارتنر": "partner",
    # cities
    "الدار البيضاء": "casablanca", "كازا": "casa", "الرباط": "rabat", "مراكش": "marrakech", "طنجه": "tanger",
    "فاس": "fes", "مكناس": "meknes", "اكادير": "agadir", "سلا": "sale", "القنيطره": "kenitra", "وجده": "oujda",
    "تطوان": "tetouan", "الجديده": "el jadida",
}

# Number words (Darija Latin, Arabic script, French) -> digits, used only before a unit ("stta mlyon")
NUMBER_WORDS = {
    "wa7ed": 1, "wahed": 1, "jouj": 2, "joj": 2, "tlata": 3, "tlta": 3, "rb3a": 4, "reb3a": 4, "arba3a": 4,
    "khamsa": 5, "khmsa": 5, "stta": 6, "sta": 6, "setta": 6, "sb3a": 7, "seb3a": 7, "tmnya": 8, "tmenya": 8,
    "tmanya": 8, "ts3oud": 9, "tes3oud": 9, "t3soud": 9, "3chra": 10, "3achra": 10, "achra": 10, "hdach": 11,
    "tnach": 12, "tlttach": 13, "rb3tach": 14, "khmstach": 15, "sttach": 16, "sb3tach": 17, "tmntach": 18,
    "ts3tach": 19, "3chrin": 20, "3ochrin": 20, "tlatin": 30, "rb3in": 40, "khamsin": 50, "stin": 60, "sb3in": 70,
    "tmanin": 80, "ts3in": 90, "mya": 100, "myatayn": 200,
    "واحد": 1, "جوج": 2, "زوج": 2, "اثنين": 2, "تلاته": 3, "ثلاثه": 3, "ربعه": 4, "اربعه": 4, "خمسه": 5,
    "سته": 6, "سبعه": 7, "تمنيه": 8, "ثمانيه": 8, "تسعود": 9, "تسعه": 9, "عشره": 10, "عشرين": 20,
    "تلاتين": 30, "ثلاثين": 30, "ربعين": 40, "خمسين": 50, "ستين": 60, "سبعين": 70, "تمانين": 80, "مايه": 100,
    "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
    "dix": 10, "quinze": 15, "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100,
}
RESET_PATTERNS = r"\b(recommencer|nouvelle voiture|autre voiture|reset|reinitialiser|tomobil okhra|n3awdo)\b"


@dataclass
class Entities:
    brand: str = None
    model: str = None
    model_assumed: bool = False         # True when we guessed the exact version (e.g. "golf" -> "GOLF 7")
    year: int = None
    mileage_km: int = None
    price: int = None                   # money amount (asking price OR budget, the manager decides)
    fuel: str = None
    gearbox: str = None
    city: str = None
    bare_numbers: list = field(default_factory=list)   # numbers without unit
    skip: bool = False                  # "je ne sais pas"
    any_value: bool = False             # "kima kant" / "n'importe" = any brand/model is fine
    reset: bool = False                 # "nouvelle voiture"
    usage: str = None                   # what the car is for: famille, ville, economique, suv, luxe, premiere
    typos: list = field(default_factory=list)          # spelling fixes made, e.g. [("pugeot", "peugeot")]

    def found(self) -> dict:
        """Only the entities that were found (for display/debug)."""
        return {k: v for k, v in self.__dict__.items() if v not in (None, False, [])}


# ------------------------------------------------------------------------------------------------
# Catalog: brands, models and cities known from the dataset
# ------------------------------------------------------------------------------------------------
def _flexible_pattern(name: str) -> str:
    """Regex that accepts spaces/hyphens or not: 'GOLF 7' matches 'golf7', 'golf 7', 'golf-7'."""
    parts = re.findall(r"[a-z]+|\d+", normalize(name))
    return r"(?<![a-z0-9])" + r"[\s\-]?".join(parts) + r"(?![a-z0-9])"


class Catalog:
    def __init__(self, csv_path=CLEAN_CSV):
        df = pd.read_csv(csv_path, usecols=["brand", "model", "city"])
        df = df[~df["brand"].isin(["Autres"]) & ~df["brand"].str.isnumeric()]

        brand_counts = df["brand"].value_counts()
        self.brands = brand_counts[brand_counts >= 10].index.tolist()
        self.model_counts = df.groupby(["brand", "model"]).size()      # (brand, model) -> number of listings

        # --- brand patterns (name + aliases), longest first ---
        self.brand_patterns = []
        for b in self.brands:
            names = {normalize(b)} | set(BRAND_ALIASES.get(b, []))
            for n in names:
                self.brand_patterns.append((re.compile(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])"), b, len(n)))
        self.brand_patterns.sort(key=lambda x: -x[2])

        # --- model patterns per brand ---
        self.models_by_brand = {}
        for (b, m), n in self.model_counts.items():
            if b not in self.brands or n < 2 or re.fullmatch(r"(19|20)\d\d", m.strip()):
                continue
            norm = normalize(m)
            needs_brand = norm.isdigit() or len(norm.replace(" ", "")) <= 2 or norm in COMMON_WORDS
            self.models_by_brand.setdefault(b, []).append(
                {"name": m, "pattern": re.compile(_flexible_pattern(m)), "count": int(n), "needs_brand": needs_brand,
                 "first_word": re.findall(r"[a-z]+", norm)[0] if re.findall(r"[a-z]+", norm) else None,
                 "length": len(norm)})
        for b in self.models_by_brand:   # longest names first: "Sandero Stepway" before "Sandero"
            self.models_by_brand[b].sort(key=lambda d: (-d["length"], -d["count"]))

        # --- cities (at least 20 listings) + aliases ---
        city_counts = df["city"].value_counts()
        self.city_patterns = []
        for c in city_counts[city_counts >= 20].index:
            names = {normalize(c)} | set(CITY_ALIASES.get(c, []))
            for n in names:
                self.city_patterns.append((re.compile(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])"), c, len(n)))
        self.city_patterns.sort(key=lambda x: -x[2])

        # --- vocabulary for typo fixing: brand names/aliases + first word of popular models ---
        vocab = set()
        for b in self.brands:
            vocab |= {w for n in {normalize(b)} | set(BRAND_ALIASES.get(b, [])) for w in n.split()}
        for b, models in self.models_by_brand.items():
            vocab |= {d["first_word"] for d in models if d["first_word"] and d["count"] >= 20}
        self.vocab = sorted(w for w in vocab if len(w) >= 4 and w.isalpha() and w not in COMMON_WORDS)
        # ordinary words of our training sentences must never be "corrected" into a car name
        self.known_words = set(KNOWN_EXTRA)
        try:
            texts = pd.read_csv(ROOT / "intents.csv", encoding="utf-8")["text"].astype(str)
            self.known_words |= {w for t in texts for w in re.findall(r"[a-z0-9]+", normalize(t))}
        except FileNotFoundError:
            pass
        from .emotions import LEXICON           # words of the emotion lexicon are ordinary words too
        self.known_words |= {w for v in LEXICON.values() for w in re.findall(r"[a-z0-9]+", v) if len(w) >= 4}
        self.known_words -= set(self.vocab)

    def popular_models(self, brand: str, k: int = 5) -> list:
        models = sorted(self.models_by_brand.get(brand, []), key=lambda d: -d["count"])
        return [display_name(d["name"]) for d in models[:k]]

    def count(self, brand: str, model: str) -> int:
        return int(self.model_counts.get((brand, model), 0))


# ------------------------------------------------------------------------------------------------
# Extraction
# ------------------------------------------------------------------------------------------------
# longest Arabic words first ("رانج روفر" before shorter ones)
ARABIC_WORDS_NORM = sorted(((normalize(a), l) for a, l in ARABIC_WORDS.items()), key=lambda x: -len(x[0]))
def _blank(text: str, span) -> str:
    """Replace a found piece of text by spaces (same length, so other positions stay valid)."""
    return text[:span[0]] + " " * (span[1] - span[0]) + text[span[1]:]


def _to_float(s: str) -> float:
    return float(s.replace(",", ".").replace(" ", ""))


# "180 000" / "1 200 000" -> one number. The first group must have 2-3 digits, so "golf 7 180 000"
# is not merged into "7180000" (and the model is already removed before this step anyway).
THOUSANDS = re.compile(r"(?<![\d.,])(\d{2,3}|\d)((?:[ .]\d{3})+)(?![\d])")

# Units. An optional Darija/Arabic article can be glued in front: "6 lmlyon", "6 l mlyon", "6 المليون".
ART = r"(?:l|el|al|ال|ل)?\s*"
ALF = r"(?:alf|alaf|alef|mille|الف|الاف|لاف)"
MLY = r"(?:mlyon|mlyoun|melyoun|melyon|mlayn|mlayen|mlayin|malyon|mlyon|مليون|ملايين|ملاين|مليونات)"
CUR = r"(?:dh|dhs|mad|dirhams?|derhem|drahem|درهم|دراهم|درهيم)"
KM = r"(?:km|kms|kilometres?|kilometrage|kilo|klm|كيلومتر|كيلوميتر|كلم|كم|كيلو)"
END = r"(?![a-z0-9\u0600-\u06ff])"          # end of a word, also for Arabic letters
NUM = r"(\d+(?:[.,]\d+)?)"

KM_RE = re.compile(NUM + r"\s*(?:(k)|" + ART + r"(" + ALF + r")|(000))?\s*" + KM + END)
MONEY_RE = re.compile(
    NUM + r"\s*(?:(k)" + END + r"|" + ART + r"(" + ALF + r")|" + ART + r"(" + MLY + r")|(millions?))?"
    r"\s*(" + CUR + r")?" + END)
YEAR_RE = re.compile(r"(?<!\d)(19[89]\d|20[0-2]\d)(?!\d)")


def _money_value(num: float, k, alf, mly, million, currency):
    """Convert a number + unit into dirhams. Returns None if it is not money."""
    if k or alf:
        return num * 1_000                 # "95k", "95 alf", "95 الف" = 95 000 DH
    if mly:
        if "مليون" in mly and currency and num < 5:
            return num * 1_000_000         # "1.2 مليون درهم" written formally = 1 200 000 DH
        return num * 10_000                # Darija: 1 "mlyon" = 1 million centimes = 10 000 DH
    if million:
        # "1.2 million dh" = 1 200 000 DH, but "8 millions" for a used car usually means 8 mlyon (Darija)
        return num * 1_000_000 if num < 5 else num * 10_000
    if currency:
        return num if num >= 1000 else num * 1000   # "95 dh" is surely "95 000 dh"
    return None


def _words_to_digits(t: str) -> str:
    """'stta mlyon' -> '6 mlyon', 'سته المليون' -> '6 المليون' (only when a unit follows the number word)."""
    words = "|".join(sorted(map(re.escape, NUMBER_WORDS), key=len, reverse=True))
    unit = r"(?=\s*(?:" + ART + r"(?:" + ALF + "|" + MLY + r")|millions?|" + CUR + "|" + KM + r"))"
    return re.sub(r"(?<![a-z0-9\u0600-\u06ff])(" + words + r")(?![a-z0-9\u0600-\u06ff])" + unit,
                  lambda m: str(NUMBER_WORDS[m.group(1)]), t)


def _arabic_to_latin(t: str) -> str:
    """Replace known Arabic-script car words by their Latin form so the catalog patterns find them."""
    for ar, lat in ARABIC_WORDS_NORM:
        t = re.sub(r"(?<![\u0600-\u06ff])(?:ال|ب|ف)?" + re.escape(ar) + r"(?![\u0600-\u06ff])", f" {lat} ", t)
    return t


def _partial_in_brand(t: str, catalog: Catalog, brand: str) -> bool:
    """Does the text contain the first word of a model of this brand? ("golf" -> Volkswagen: yes)"""
    return any(d["first_word"] and len(d["first_word"]) >= 4 and d["first_word"] not in COMMON_WORDS
               and re.search(r"(?<![a-z0-9])" + d["first_word"] + r"(?![a-z0-9])", t)
               for d in catalog.models_by_brand.get(brand, []))


def extract(text: str, catalog: Catalog, known_brand: str = None) -> Entities:
    """Find all entities in a user message. `known_brand` = brand remembered from the conversation."""
    e = Entities()
    t = normalize(text)
    e.skip = bool(re.search(SKIP_PATTERNS, t))
    e.reset = bool(re.search(RESET_PATTERNS, t))
    e.any_value = bool(re.search(ANY_PATTERNS, t))
    t = re.sub(r"\s+", " ", _arabic_to_latin(t)).strip()   # "لوغان" -> "logan", "الدار البيضاء" -> "casablanca"
    t = _words_to_digits(t)          # "stta mlyon" -> "6 mlyon"
    for usage, pattern in USAGES.items():
        if re.search(pattern, t):
            e.usage = usage
            break
    t, e.typos = fix_typos(t, catalog)   # "pugeot" -> "peugeot", "golff" -> "golf"

    # 1) Brand -----------------------------------------------------------------------------------
    for pat, brand, _ in catalog.brand_patterns:
        m = pat.search(t)
        if m:
            e.brand = brand
            if brand == "Land Rover" and "range" in m.group(0):
                pass                      # keep "range rover" in the text: it is also part of model names
            else:
                t = _blank(t, m.span())
            break

    # 2) Model -------------------------------------------------------------------------------------
    brand_for_model = e.brand or known_brand
    candidates = []
    search_brands = [brand_for_model] if brand_for_model else list(catalog.models_by_brand)
    for b in search_brands:
        for d in catalog.models_by_brand.get(b, []):
            if d["needs_brand"] and not brand_for_model:
                continue
            if not brand_for_model and d["count"] < 20:      # without brand, only well-known models
                continue
            m = d["pattern"].search(t)
            if m:
                candidates.append((d["length"], d["count"], b, d, m.span()))
    if not candidates and known_brand and not e.brand:
        # The remembered brand has no such model: the user may be talking about ANOTHER car
        # ("Golf 7..." then "logan 2017"). Look for a well-known model of any brand.
        other = extract(text, catalog)
        if other.model and other.brand != known_brand and not _partial_in_brand(t, catalog, known_brand):
            return other
    if candidates:
        _, _, b, d, span = max(candidates, key=lambda c: (c[0], c[1]))   # longest, then most common
        e.model, e.brand = d["name"], e.brand or b
        t = _blank(t, span)
    else:
        # Partial match: "golf" -> the most common "Golf ..." version (we tell the user we assumed it)
        partial = []
        for b in search_brands:
            for d in catalog.models_by_brand.get(b, []):
                fw = d["first_word"]
                if fw and len(fw) >= 4 and fw not in COMMON_WORDS and (brand_for_model or d["count"] >= 20) \
                        and re.search(r"(?<![a-z0-9])" + fw + r"(?![a-z0-9])", t):
                    partial.append((d["count"], b, d))
        if partial:
            _, b, d = max(partial, key=lambda c: c[0])
            e.model, e.brand, e.model_assumed = d["name"], e.brand or b, True
            t = re.sub(r"(?<![a-z0-9])" + d["first_word"] + r"(?![a-z0-9])", " ", t, count=1)

    # 3) Fuel, gearbox, city (word lists) ---------------------------------------------------------
    for value, words in FUELS.items():
        if re.search(r"(?<![a-z])(" + "|".join(words) + r")(?![a-z])", t):
            e.fuel = value
            break
    for value, words in GEARBOXES.items():
        if re.search(r"(?<![a-z])(" + "|".join(words) + r")(?![a-z])", t):
            e.gearbox = value
            break
    for pat, city, _ in catalog.city_patterns:
        m = pat.search(t)
        if m:
            e.city = city
            t = _blank(t, m.span())
            break

    # 4) Numbers ---------------------------------------------------------------------------------
    t = THOUSANDS.sub(lambda m: m.group(1) + m.group(2).replace(" ", "").replace(".", ""), t)

    for m in KM_RE.finditer(t):                                   # kilometres
        num = _to_float(m.group(1))
        thousands = m.group(2) or m.group(3) or m.group(4)       # "180k km", "180 alf km", "180 000km"
        e.mileage_km = int(num * 1000 if (thousands or num < 1000) else num)
        t = _blank(t, m.span())
        break

    for m in MONEY_RE.finditer(t):                                # money
        k, alf, mly, million, cur = m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        if not (k or alf or mly or million or cur):
            continue
        value = _money_value(_to_float(m.group(1)), k, alf, mly, million, cur)
        if value:
            e.price = int(value)
            t = _blank(t, m.span())
            break

    for m in YEAR_RE.finditer(t):                                 # year
        year = int(m.group(1))
        if year <= MAX_YEAR:
            e.year = year
            t = _blank(t, m.span())
            break

    # numbers without unit (the conversation manager decides what they mean, e.g. "6" -> 6 mlyon
    # when it just asked the budget; a stray "4" from "clio 4" is ignored there)
    e.bare_numbers = [_to_float(n) for n in re.findall(r"(?<![a-z\u0600-\u06ff])\d+(?:[.,]\d+)?(?![a-z\u0600-\u06ff])", t)]
    return e


# ------------------------------------------------------------------------------------------------
# Typo tolerance
# ------------------------------------------------------------------------------------------------
def fix_typos(t: str, catalog: Catalog):
    """Correct misspelt car names with difflib (similarity of letters, 0..1).

    Only words of 4+ letters that are NOT ordinary words of our sentences are checked, and the
    correction must be very close (ratio >= 0.8, same first letter): "pugeot" -> "peugeot", "mercedez" -> "mercedes",
    "dacai" -> "dacia". Normal Darija/French words are never touched.
    """
    fixes = []
    def repl(m):
        w = m.group(0)
        if len(w) < 4 or w in catalog.known_words or w in catalog.vocab:
            return w
        best = difflib.get_close_matches(w, catalog.vocab, n=1, cutoff=0.8)
        if best and best[0][0] == w[0]:          # people rarely mistype the FIRST letter of a name
            fixes.append((w, best[0]))
            return best[0]
        return w
    return re.sub(r"(?<![a-z0-9])[a-z]+(?![a-z0-9])", repl, t), fixes


# ------------------------------------------------------------------------------------------------
# Several cars in one message (for comparisons): "Logan wla Sandero ?", "Golf 7 vs Clio 4 2016"
# ------------------------------------------------------------------------------------------------
SPLIT_CARS = re.compile(r"(?<![a-z\u0600-\u06ff])(?:ou|wla|ola|wala|walla|vs|versus|contre|et|avec|w|o|ولا|او|أو|و|مع)"
                        r"(?![a-z\u0600-\u06ff])|[/,;|]")


def extract_cars(text: str, catalog: Catalog) -> list:
    """Return a list of cars [{brand, model, year, model_assumed}] found in the message (no duplicates)."""
    cars, last_brand = [], None
    for part in SPLIT_CARS.split(text.lower()):
        if not part.strip():
            continue
        e = extract(part, catalog)                        # its own brand first ("... vs Clio 4")
        if not e.model and last_brand:
            e = extract(part, catalog, known_brand=last_brand)
        if e.model:
            car = {"brand": e.brand, "model": e.model, "year": e.year, "model_assumed": e.model_assumed}
            if not any(c["model"] == car["model"] and c["brand"] == car["brand"] for c in cars):
                cars.append(car)
            last_brand = e.brand                 # "peugeot 208 ou 308" -> the 308 is also a Peugeot
        elif e.year and cars and not cars[-1]["year"]:
            cars[-1]["year"] = e.year
    years = [c["year"] for c in cars if c["year"]]
    for c in cars:                               # "Golf 7 wla Clio 4 2016": the year is for both
        c["year"] = c["year"] or (years[0] if years else None)
    return cars
