"""
Response templates (French). The bot never invents text: it fills these templates with the
results of the tools. Several variants are given for simple answers so the bot sounds less robotic.
Formatting: **bold** and "• " bullets; the website turns them into HTML.
"""
import random

from .text_utils import display_name, fmt_mad
from .tools import USAGE_FR
from .emotions import FR_TEXTS as EQ              # noqa: F401  (emotional sentences, used as voice(...).EQ)

DISCLAIMER = ("*Ceci est un conseil basé sur ~73 000 annonces marocaines de 2024, pas une garantie. "
              "Faites toujours inspecter la voiture par un mécanicien et vérifiez les papiers.*")

GREETING = [
    "Salam ! Je suis **Moroccan Used Cars AI**, votre conseiller pour les voitures d'occasion au Maroc.",
    "Bonjour ! Ici **Moroccan Used Cars AI**. Je vous aide à acheter une voiture d'occasion au bon prix.",
    "Ahlan ! Je suis **Moroccan Used Cars AI**, prêt à analyser une voiture pour vous.",
]
CAPABILITIES = ("Je peux :\n"
                "• **estimer le prix** d'une voiture (ex : « Combien vaut une Clio 4 2017 ? »)\n"
                "• **évaluer une annonce** (ex : « Golf 7 2016, 180 000 km à 150 000 DH, bon prix ? »)\n"
                "• **proposer des voitures** pour votre budget et votre usage (ex : « bghit tomobil l l3ayla b 12 mlyon »)\n"
                "• **comparer deux voitures** (ex : « Logan wla Sandero 2018 ? »)\n"
                "• dire **combien une voiture perd par an** (ex : « chhal katn9ss Golf 7 f l3am ? »)\n"
                "• trouver **la ville où elle est moins chère** (ex : « fin nchri Duster rkhissa ? »)")
THANKS = [
    "Avec plaisir ! N'hésitez pas si vous avez une autre voiture à vérifier.",
    "De rien, bslama ! Bonne chance pour votre achat ",
    "Merci à vous ! Je reste là si vous voulez analyser une autre annonce.",
]
UNKNOWN = [
    "Désolé, je n'ai pas compris . Je suis spécialisé dans les voitures d'occasion.",
    "Hmm, je ne suis pas sûr de comprendre. Je parle surtout de voitures d'occasion .",
]
NO_BRAND = "D'accord, sans préférence de marque. "
NOTED = "Noté. "
NO_CAR = "Je n'ai pas reconnu de voiture. "
RESET = "C'est noté, on recommence à zéro.  Quelle voiture voulez-vous analyser ?"

# Questions for missing details
QUESTIONS = {
    "brand": "Quelle est la **marque** de la voiture ? (ex : Dacia, Renault, Volkswagen…)",
    "model": "Quel **modèle** de {brand} ? (ex : {examples})",
    "year": "De quelle **année** est la {car} ?",
    "mileage_km": "Quel est le **kilométrage** ? (ex : 150 000 km — ou répondez « je ne sais pas »)",
    "price": "Quel est le **prix demandé** par le vendeur ? (ex : 95 000 DH, 95 alf, 9.5 mlyon)",
    "budget": "Quel est votre **budget** ? (ex : 80 000 DH, 80 alf, 8 mlyon)",
    "car2": "Avec quelle voiture voulez-vous comparer la **{car}** ? (ex : {examples})",
    "compare": "Quelles **deux voitures** voulez-vous comparer ? (ex : « Logan wla Sandero », « Golf 7 vs Clio 2016 »)",
}

DECISION_ICON = {"Acheter": "", "Négocier": "", "Ne pas acheter": ""}
VERDICT_ICON = {"Bonne affaire": "", "Prix correct": "", "Trop cher": ""}


def car_label(car: dict) -> str:
    parts = [display_name(car.get("brand") or ""), display_name(car.get("model") or "")]
    if car.get("year"):
        parts.append(str(car["year"]))
    return " ".join(p for p in parts if p).strip()


def car_details(used: dict) -> str:
    fuel = {"Diesel": "diesel", "Petrol": "essence", "Hybrid": "hybride", "Electric": "électrique", "LPG": "GPL"}
    gear = {"Manual": "manuelle", "Automatic": "automatique"}
    return (f"{used['mileage_km']:,} km · {fuel.get(used['fuel'], used['fuel'])} · boîte {gear.get(used['gearbox'], used['gearbox'])}"
            .replace(",", " "))


def greeting(with_capabilities=True) -> str:
    return random.choice(GREETING) + ("\n\n" + CAPABILITIES if with_capabilities else "")


def thanks() -> str:
    return random.choice(THANKS)


def unknown() -> str:
    return random.choice(UNKNOWN) + "\n\n" + CAPABILITIES


def assumed_note(car: dict) -> str:
    if car.get("model_assumed"):
        return (f"\n_(J'ai supposé le modèle **{display_name(car['model'])}** ; "
                f"précisez la version si c'est une autre.)_")
    return ""


def prediction(car: dict, r: dict) -> str:
    rel = {"bonne": "bonne ", "moyenne": "moyenne ", "faible": "faible  (modèle rare)"}[r["reliability"]]
    txt = (f"**Prix juste estimé : {fmt_mad(r['fair_price'])}** pour une {car_label(car)}\n"
           f"• Fourchette habituelle : **{fmt_mad(r['low'])} – {fmt_mad(r['high'])}**\n"
           f"• Hypothèses : {car_details(r['car_used'])}\n"
           f"• Fiabilité de l'estimation : {rel} ({r['n_similar_listings']} annonces de ce modèle)")
    if not car.get("mileage_km"):
        txt += "\n• Kilométrage non précisé : j'ai utilisé le kilométrage habituel pour cet âge."
    txt += assumed_note(car)
    txt += "\n\nVous avez une annonce pour cette voiture ? Donnez-moi le **prix demandé** et je vous dis si c'est une bonne affaire."
    return txt + "\n\n" + DISCLAIMER


def evaluation(car: dict, r: dict) -> str:
    lines = [f"**Recommandation : {r['decision'].upper()}**",
             f"{VERDICT_ICON[r['verdict']]} Verdict : **{r['verdict']}** pour la {car_label(car)} "
             f"à {fmt_mad(r['asking_price'])}",
             f" Prix juste estimé : **{fmt_mad(r['fair_price'])}** "
             f"(écart : {r['diff_pct']:+.0f} %)", "", "**Pourquoi ?**"]
    lines += [f"• {x}" for x in r["reasons"]]
    if r["warnings"]:
        lines += ["", "** Points d'attention**"] + [f"• {w}" for w in r["warnings"]]
    return "\n".join(lines) + assumed_note(car) + "\n\n" + DISCLAIMER


def budget(res: dict) -> str:
    b = fmt_mad(res["budget"])
    if not res["options"]:
        return (f"Avec **{b}**, je ne trouve pas assez d'annonces correspondant à vos critères. "
                "Essayez d'augmenter le budget ou d'enlever un filtre (carburant, boîte, marque).")
    filters = []
    f = res["filters"]
    if f.get("fuel"):
        filters.append({"Diesel": "diesel", "Petrol": "essence", "Hybrid": "hybride", "Electric": "électrique"}.get(f["fuel"], f["fuel"]))
    if f.get("gearbox"):
        filters.append({"Manual": "boîte manuelle", "Automatic": "boîte automatique"}[f["gearbox"]])
    if f.get("brand"):
        filters.append(display_name(f["brand"]))
    if f.get("usage"):
        filters.append("voiture " + USAGE_FR[f["usage"]])
    head = f" Avec **{b}**" + (f" ({', '.join(filters)})" if filters else "") + \
           f", vous pouvez viser en général une voiture de **{res['typical_year']}** environ. Quelques idées :"
    lines = [head]
    for o in res["options"]:
        lines.append(f"• **{o['brand']} {o['model']} {o['year']}** — prix médian {fmt_mad(o['median_price'])} "
                     f"({o['n_listings']} annonces)")
    lines.append("\n Les modèles avec beaucoup d'annonces (Dacia, Renault, Peugeot, VW…) sont plus faciles à "
                 "revendre et leurs pièces sont moins chères.")
    if not (f.get("fuel") or f.get("gearbox")):
        lines.append("Précisez **diesel/essence** ou **manuelle/automatique** pour affiner. "
                     "Quand vous trouvez une annonce, envoyez-la-moi pour vérifier le prix !")
    return "\n".join(lines) + "\n\n" + DISCLAIMER


def explain(info: dict) -> str:
    return (
        "**Comment j'estime le prix ?**\n"
        f"J'utilise un modèle de machine learning (**XGBoost**) entraîné sur **{info['n_train']:,} annonces** ".replace(",", " ") +
        "marocaines de 2024 (dataset MUCars-2024).\n\n"
        "**Les facteurs les plus importants** (dans l'ordre) :\n"
        "• **L'âge** : de loin le plus important. "
        f"Une voiture de 10 ans vaut en médiane **{info['value_10y']:.0%}** du prix d'une voiture de 1 an.\n"
        "• **Le modèle et la marque** : une Range Rover ne se vend pas comme une Logan.\n"
        "• **La boîte de vitesses** : les automatiques sont plus chères.\n"
        "• **Le carburant et le kilométrage** : plus de kilomètres = prix plus bas.\n"
        "• La ville, le nombre de portes ou « première main » changent très peu le prix.\n\n"
        f"**Précision** : erreur moyenne d'environ **{fmt_mad(info['mae'])}** ; pour la moitié des voitures, "
        f"l'erreur est inférieure à **{info['median_err']:.0f} %**. Je donne donc toujours une **fourchette**, "
        "et je suis moins fiable pour les modèles rares."
    )


# ----------------------------------------------------------------------------------------------
# New skills
# ----------------------------------------------------------------------------------------------
def _name(car: dict) -> str:
    return f"{display_name(car['brand'])} {display_name(car['model'])}"


def comparison(r: dict) -> str:
    a, b = r["cars"]
    names = [f"{c['brand']} {c['model']}" for c in (a, b)]
    year = f"{r['year']}" + (" (année typique de ces modèles)" if r["year_assumed"] else "")
    lines = [f"**Comparaison : {names[0]} vs {names[1]}** — modèles de {year}", ""]
    for c, n in zip((a, b), names):
        lines.append(f"• **{n}** : prix juste ≈ **{fmt_mad(c['price'])}** · perd ~**{c['rate_per_year']:.1f} %** "
                     f"de sa valeur par an · {c['n_listings']} annonces")
    lines += ["", "**Ce qu'il faut retenir**",
              f"• Moins chère : **{names[r['cheaper']]}** (écart de {r['price_diff_pct']:.0f} %).",
              f"• Garde mieux sa valeur : **{names[r['keeps_value']]}**.",
              f"• Plus répandue (revente facile, pièces moins chères) : **{names[r['popular']]}**.",
              "", f"**Mon avis : {names[r['winner']]}** gagne sur 2 critères sur 3. "
              "Mais le bon choix dépend surtout de l'état de la voiture précise : envoyez-moi l'annonce pour la vérifier."]
    return "\n".join(lines) + "\n\n" + DISCLAIMER


def depreciation(r: dict) -> str:
    name = _name(r["car"])
    faster = r["rate_per_year"] > r["avg_rate_per_year"]
    lines = [f"**Décote de la {name}** : elle perd en moyenne **{r['rate_per_year']:.1f} % de sa valeur par an** "
             f"(entre 1 et 8 ans).",
             f"• Moyenne de toutes les voitures : {r['avg_rate_per_year']:.1f} % par an → la {name} "
             + ("perd sa valeur **plus vite** que la moyenne." if faster else "**garde mieux sa valeur** que la moyenne."),
             "", "**Valeur estimée selon l'âge** (kilométrage habituel) :"]
    for p in r["curve"]:
        if p["age"] in (1, 3, 5, 8, 10):
            lines.append(f"• {p['year']} ({p['age']} an{'s' if p['age'] > 1 else ''}) : {fmt_mad(p['price'])}")
    if r.get("year"):
        lines += ["", f"**Votre {name} {r['year']}** vaut environ **{fmt_mad(r['value_now'])}** aujourd'hui, "
                      f"et environ **{fmt_mad(r['value_in_3y'])}** dans 3 ans (−{r['loss_3y_pct']:.0f} %)."]
    if r["n_listings"] < 30:
        lines.append(f"\n_Modèle peu courant ({r['n_listings']} annonces) : courbe à prendre avec prudence._")
    return "\n".join(lines) + "\n\n" + DISCLAIMER


def cities(r: dict) -> str:
    name = _name(r["car"])
    year = f"{r['year']}" + (" (année la plus fréquente)" if r["year_assumed"] else "")
    lines = [f"**Où acheter une {name} {year} ?** (même voiture, même kilométrage, seule la ville change)", "",
             "**Villes les moins chères** :"]
    lines += [f"• {c['city']} : {fmt_mad(c['price'])}" for c in r["cheapest"]]
    lines += ["", "**Villes les plus chères** :"] + [f"• {c['city']} : {fmt_mad(c['price'])}" for c in r["most_expensive"]]
    lines.append(f"\nÉcart entre la ville la moins chère et la plus chère : **{r['spread_pct']:.0f} %**.")
    if r["most_listings"]:
        lines.append("**Le plus de choix** : " + ", ".join(f"{c['city']} ({c['n']} annonces)" for c in r["most_listings"]) + ".")
    lines.append("\n_La ville influence peu le prix par rapport à l'âge et au kilométrage : comptez aussi le "
                 "déplacement et vérifiez la voiture sur place._")
    return "\n".join(lines) + "\n\n" + DISCLAIMER
