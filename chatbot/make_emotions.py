"""
make_emotions.py — writes emotions.csv, the training data of the emotion classifier (run once, then edit the CSV).

Hand-written sentences (French, Darija in Latin letters, Arabic script) for 9 feelings, plus "none":
neutral car questions taken from intents.csv (only those where the emotion lexicon finds nothing).
The test files emotions_test.csv and emotions_test_v2.csv are never copied here (checked at training).
"""
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
random.seed(7)

E = {
    "frustration": [
        "tu ne sers à rien", "t'es complètement à côté", "c'est n'importe quoi ta réponse", "tu me fais perdre mon temps",
        "je t'ai déjà dit l'année", "pourquoi tu me redemandes ça", "tu bugues ou quoi", "c'est pas ce que j'ai demandé",
        "réponds à ma question", "laisse tomber t'es nul", "ça m'énerve", "tu tournes en rond", "encore la même question !",
        "mais écoute moi", "tu ne m'aides pas du tout", "franchement décevant ce bot",
        "ma kat3awnni f walo", "ghir kat3awed nfs lhadra", "rah 9oltlik deja", "3lach kat3awed tsowel", "ma fahmtich chno bghit",
        "nta khayb", "rah dwekhtini", "safi baraka mn had lhadra", "ma kayjawbch mzyan", "had lbot ma fih walo",
        "jaweb 3la so2al dyali", "nta ghir kat3awed", "t9ele9t mnk", "ma bghitch nfs ljawab", "wach nta bot wla chno",
        "ما كتعاون فوالو", "قلتها ليك من قبل", "علاش كتعاود نفس السؤال", "جاوب على السؤال ديالي", "دوختيني", "هاد البوت خايب",
    ],
    "scam": [
        "j'ai peur de me faire avoir", "comment ne pas se faire escroquer", "le vendeur me semble louche", "c'est peut-être une fraude",
        "les papiers ont l'air faux", "le compteur a été trafiqué je pense", "il veut une avance avant que je voie la voiture",
        "voiture volée ?", "c'est pas une arnaque ?", "méfiance avec ce vendeur", "comment vérifier les papiers", "vendeur pas honnête",
        "il refuse que je l'emmène chez le mécanicien", "le prix est trop beau pour être vrai", "piège ou bonne affaire ?",
        "khayef ykoun nassab", "lbayaa ma3jbnich", "talb mni l3arboun 9bel ma nchouf tomobil", "lwra9 ma wad7inch",
        "lcompteur mrej3", "lcompteur m9ad", "had chi fih l'ghech", "ghadi ynsbo 3liya", "tomobil masrou9a ?", "kayn chi ghech",
        "kifach n3ref ila kan nassab", "ma bghach ykhlini nchoufha 3nd mécanicien", "rkhissa bzaf, fiha chi haja",
        "خايف ينصبو عليا", "البياع ما عجبنيش", "الأوراق ماشي واضحين", "العداد مرجع", "طلب مني العربون قبل ما نشوفها", "فيها الغش",
    ],
    "worry": [
        "je suis nerveux", "ça me tracasse", "je stresse de faire une erreur", "j'ai peur de regretter", "j'ai peur de mal choisir",
        "et si elle tombe en panne ?", "je ne veux pas me tromper", "c'est beaucoup d'argent pour moi, j'ai peur",
        "je doute beaucoup", "j'ai un mauvais pressentiment", "je flippe un peu", "je suis anxieux à l'idée d'acheter",
        "ça me fait peur de dépenser autant", "je ne dors plus à cause de ça", "j'hésite et ça me stresse",
        "ana mkhl3", "khayef nghlat", "khayef ntb3 tomobil khayba", "m9el9 bzaf mn had lchra", "mtwatar", "ma n3asch mzyan b had lmouchkil",
        "khayef tkhsser lia mn ba3d", "khayef ndem", "kat9l9ni had l9adiya", "ma mrta7ch", "khayef nkhser flousi", "rassi msda3 b had tomobil",
        "خايف نغلط", "مقلق بزاف", "كنخاف نندم", "ماشي مرتاح", "متوتر بزاف", "كتقلقني هاد القضية", "خايف نخسر فلوسي",
    ],
    "money_stress": [
        "je n'ai pas un gros budget", "mes moyens sont limités", "je dois faire attention à l'argent", "c'est la crise pour moi",
        "fin de mois difficile", "j'ai peu d'économies", "je ne peux pas dépasser un petit montant", "je suis à découvert",
        "je dois économiser", "tout est trop cher pour moi", "je n'ai qu'un petit salaire", "les prix sont trop élevés pour moi",
        "je ne peux pas payer plus", "argent limité", "je vis avec peu",
        "lflous ma kaynach", "ma3endich lflous", "lhala d9a", "mzyer bzaf had chhar", "ghir chwiya dyal lflous", "salaire sghir",
        "ma ndrch nzid", "kolchi ghali 3liya", "ma 9adrch nkhalles kter", "jm3t ghir chwiya", "ma3ndi ghir had lbudget sghir",
        "lflous m7dodin", "ana tlmid ma3ndich flous", "ana etudiant w flous 9lal",
        "ماعنديش الفلوس", "الحالة ديقة", "الفلوس محدودين", "كلشي غالي عليا", "ما نقدرش نخلص كثر", "أنا طالب والفلوس قلال",
    ],
    "sadness": [
        "je suis déçue", "ça me rend triste", "j'ai raté l'occasion", "la voiture que je voulais est vendue",
        "dommage pour moi", "je suis abattu", "j'ai perdu de l'argent avec ma dernière voiture", "c'est décourageant",
        "je n'ai pas eu de chance", "ça me fait mal au coeur", "j'y croyais vraiment", "quel dommage", "je suis dégoutée",
        "fatet 3liya lfor9a", "tbaa3t lia tomobil", "t9ehert", "7zent", "ma 3endich zher", "khsart flous f tomobil l9dima",
        "kont baghiha bzaf", "mskin ana", "tkhyebt", "dmo3 ghir", "ma tsahlatch", "ga3 ma kayn zher",
        "فاتت عليا الفرصة", "تقهرت", "حزنت", "ما عنديش الزهر", "خسرت فلوس فالطوموبيل القديمة", "كنت باغيها بزاف",
    ],
    "beginner": [
        "je ne connais rien aux voitures", "c'est ma première voiture", "premier achat de voiture", "je viens d'avoir le permis",
        "je suis novice", "je n'ai jamais acheté de voiture", "je ne sais pas par où commencer", "c'est nouveau pour moi",
        "je débute dans l'achat de voitures", "aide un débutant", "jeune permis", "je n'ai aucune expérience",
        "awel tomobil ghadi nchri", "jamais chrit tomobil", "ma3endi hta khibra", "jdid f had chi", "mazal ma chrit hta tomobil",
        "khdit lpermis jdid", "ma kanfhem walo f tomobilat", "ma n3ref mnin nbda", "bghit nt3llem kifach nchri",
        "أول طوموبيل", "عمري ما شريت طوموبيل", "ما عندي حتى خبرة", "جديد فهاد الشي", "خديت البيرمي جديد", "ما نعرف منين نبدا",
    ],
    "confusion": [
        "je n'ai pas compris", "c'est flou", "je suis perdu", "tu peux répéter ?", "ça veut dire quoi fourchette",
        "explique moi autrement", "c'est trop technique", "je ne vois pas ce que tu veux dire", "c'est confus",
        "reformule stp", "pas compris ta réponse", "je suis largué",
        "ma fhamtch", "ma wd7atch", "chno bghiti t9oul", "3awd chr7 liya", "chr7 liya b sahel", "ma fhamt walo",
        "chno hia fourchette", "m3e9da bzaf", "dyakh", "tlefti liya",
        "ما فهمتش", "شرح ليا بالساهل", "شنو بغيتي تقول", "ما وضحاتش", "معقدة بزاف", "عاود شرح ليا",
    ],
    "urgency": [
        "j'ai besoin d'une réponse rapide", "je dois décider aujourd'hui", "le vendeur attend ma réponse", "c'est pressé",
        "j'ai pas le temps", "réponds vite", "il y a un autre acheteur", "je dois acheter cette semaine", "c'est urgent svp",
        "le vendeur part ce soir", "dépêche toi",
        "khassni njaweb lbayaa daba", "kayn wahed akhor baghiha", "ghadi ybi3ha lyoum", "jaweb dghya", "ma3ndich lw9t",
        "khassni nchri had simana", "zreb 3liya", "lbayaa kaytsna", "daba daba 3afak",
        "ضروري اليوم", "جاوب دغيا", "البياع كيتسنا", "كاين واحد آخر باغيها", "ما عنديش الوقت",
    ],
    "joy": [
        "trop content", "je suis ravi", "quelle bonne nouvelle", "youpi", "j'adore", "c'est génial ça", "je suis aux anges",
        "enfin j'ai trouvé la voiture de mes rêves", "trop cool merci", "magnifique", "incroyable", "je suis heureuse",
        "far7an bzaf", "fr7tini", "zwin bzaf hadchi", "nadi", "wa3er", "hamdoulah l9itha", "tbarkallah 3lik fr7tini",
        "mzyan bzaf", "top hadchi", "rani far7ana",
        "فرحان بزاف", "فرحتيني", "زوين بزاف", "الحمد لله لقيتها", "واعر", "ناضي",
    ],
}


def main():
    import pandas as pd
    from chatbot.emotions import detect_emotion
    held = set()
    for name in ("emotions_test.csv", "emotions_test_v2.csv"):
        if (ROOT / name).exists():
            held |= set(pd.read_csv(ROOT / name, encoding="utf-8")["text"].str.lower())
    rows = [(t, e) for e, ts in E.items() for t in ts if t.lower() not in held]
    # "none": neutral car questions from intents.csv where the lexicon finds no feeling
    intents = pd.read_csv(ROOT / "intents.csv", encoding="utf-8")
    neutral = [t for t in intents["text"] if not detect_emotion(t).name and t.lower() not in held]
    rows += [(t, "none") for t in random.sample(neutral, 300)]
    with open(ROOT / "emotions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["text", "emotion"])
        w.writerows(rows)
    print(pd.Series([e for _, e in rows]).value_counts().to_string())


if __name__ == "__main__":
    main()
