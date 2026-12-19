"""Small text helpers shared by the intent classifier and the entity extractor."""
import re
import unicodedata


def strip_accents(text: str) -> str:
    """'Fès Kénitra' -> 'Fes Kenitra' (users often type without accents)."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


# Arabic script: unify letter variants so "المليون" / "المليون" / "ألف" / "الف" are written the same way.
# (strip_accents already removes the Arabic short vowels and the hamza on alef: "أ" -> "ا")
ARABIC_MAP = str.maketrans({
    "ى": "ي", "ة": "ه", "ـ": "",                        # alif maqsura, ta marbuta, tatweel
    "،": ",", "؟": "?", "٫": ".",                        # Arabic punctuation
    **{a: str(i) for i, a in enumerate("٠١٢٣٤٥٦٧٨٩")},  # Arabic-Indic digits -> 0-9
    **{a: str(i) for i, a in enumerate("۰۱۲۳۴۵۶۷۸۹")},  # Persian digits -> 0-9
})


def normalize(text: str) -> str:
    """Lower case, no accents, unified Arabic letters, single spaces, apostrophes -> space."""
    text = strip_accents(str(text)).lower().translate(ARABIC_MAP)
    text = re.sub(r"[’'`]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_intent(text: str) -> str:
    """Normalisation used by the intent classifier: numbers become the token 'num'.

    The exact number does not matter for the intent ("budget 80000" and "budget 95000"
    are the same intent), so we replace every number by the same word.
    """
    text = normalize(text)
    return re.sub(r"\d+([.,]\d+)?", " num ", text)


def display_name(name: str) -> str:
    """Nice display of names found in the data: 'GOLF 7' -> 'Golf 7', 'mini' -> 'Mini', 'BMW' stays."""
    if name.islower():   # capitalise real words only: 'sandero stepway' -> 'Sandero Stepway', 'i 10' stays
        return " ".join(w.capitalize() if len(w) >= 3 and w.isalpha() else w for w in name.split())
    if name.isupper() and "-" not in name and (" " in name or len(name) >= 5):
        return name.title()
    return name


def fmt_mad(x: float) -> str:
    """125000 -> '125 000 DH'."""
    return f"{x:,.0f} DH".replace(",", " ")
