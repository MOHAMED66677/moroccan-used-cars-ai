"""
more_intents.py — training data v4 (imported by make_intents.py).

Why? The first sentences were quite "clean". Real users write like on WhatsApp: no accents, SMS
abbreviations, French + Darija in the same sentence, Arabic script, several spellings of the same
Darija word (chhal / ch7al / shhal, 9 / q, 3 / a). This file adds:
  * MORE      : hand-written natural sentences for every intent
  * TEMPLATES : sentences with {car}/{year}/{price}/{km}/{budget} filled with many more car models
  * AR_TEMPLATES : the same in Arabic script, with Arabic car names
The held-out test file intents_test_v2.csv is NEVER copied here (checked by train_intents.py).
"""

MORE_CARS = ["Logan", "Sandero", "Dokker", "Duster", "Lodgy", "Clio", "Clio 4", "Megane", "Kangoo", "Captur", "Symbol",
             "208", "308", "2008", "3008", "301", "Partner", "Golf 6", "Golf 7", "Polo", "Passat", "Tiguan", "Touareg",
             "Caddy", "Accent", "i10", "i20", "Tucson", "Santa Fe", "Elantra", "Picanto", "Rio", "Sportage", "Cerato",
             "Yaris", "Corolla", "Hilux", "Rav4", "C3", "C4", "C-Elysee", "Berlingo", "Ibiza", "Leon", "Octavia",
             "Fabia", "Focus", "Fiesta", "Kuga", "Palio", "Punto", "Tipo", "500", "Qashqai", "Micra", "Corsa", "Astra",
             "Classe C", "Classe E", "Serie 3", "Serie 5", "A3", "A4", "Q5", "Evoque", "Jeep Renegade", "Swift", "Civic"]
AR_CARS = ["لوغان", "سانديرو", "داستر", "دوكر", "كليو", "ميغان", "كانغو", "غولف", "بولو", "باسات", "توسان", "أكسنت",
           "بيكانتو", "ياريس", "كورولا", "بارتنر", "سيمبول", "بيرلينغو", "إيبيزا", "فوكس", "باليو", "كادي", "تيغوان"]

MORE = {
    "greeting": [
        "slt", "slt cv", "bjr", "bsr", "salam cv", "salam labas", "salam 3lik", "salamo 3alaykom", "salamou alaykoum",
        "salam a khay", "salam a 3chiri", "salam a lbot", "ahla", "ahlan sahbi", "mar7ba", "marhba bik",
        "sbah nour", "sbah lkhir 3lik", "msa nour", "msa lkhir a khoya", "bonjour bonjour", "bonjour a tous",
        "salut le conseiller", "hello there", "hi", "bonsoir monsieur le bot", "re", "re salam", "wesh", "wach labas",
        "kidayr", "kidayra", "ki dayr labas", "labas 3likom", "salam, chi wahed hna ?", "allo", "allo kayn chi wahed",
        "سلام", "سلام لاباس", "صباح الخير", "مسا الخير", "اهلا", "مرحبا", "سلام كيداير", "السلام عليكم خويا",
        "اهلا وسهلا", "سلام عليكم لاباس عليك",
    ],
    "thanks": [
        "mrc", "mrc bcp", "merci bcp", "merci infiniment khoya", "merci frero", "thx", "thanks", "thank you",
        "choukran", "chokran bzaf", "choukran a sahbi", "shokran", "chokran 3la kolchi", "lah ijazik bikhir",
        "allah ijazik bkhir", "lah yrhm lwalidin", "allah yr7am lwalidin", "baraka llahou fik", "tbarkallah 3lik",
        "lah ykhlik", "allah ykhalik", "yaatik se7a", "ya3tik saha", "lah y3tik saha", "merci c'est top",
        "merci ça m'aide beaucoup", "merci pour les conseils", "merci, je vais négocier", "parfait, merci",
        "c'est parfait merci beaucoup", "super, ça m'a bien aidé", "merci, tu m'as sauvé", "nadi, choukran",
        "wa3er choukran", "ok chokran", "safi choukran", "صافي شكرا", "شكرا", "شكرا بزاف", "الله يرحم الوالدين",
        "تبارك الله عليك", "الله يعطيك الصحة خويا", "بارك الله فيك", "يعطيك الصحة", "مرسي", "مرسي بزاف",
    ],
    "explain_factors": [
        "comment tu calcules le prix", "comment tu estimes", "c'est quoi ta méthode", "sur quoi tu te bases",
        "d'où viennent tes données", "tes chiffres viennent d'où", "tu es fiable ?", "ton estimation est précise ?",
        "quelle est ta marge d'erreur", "pourquoi tu donnes une fourchette", "c'est quoi la fourchette",
        "le kilométrage compte beaucoup ?", "l'année compte plus que le kilométrage ?", "diesel ou essence, ça change le prix ?",
        "la boîte auto augmente le prix ?", "la ville change quelque chose ?", "première main ça compte ?",
        "pourquoi les allemandes sont chères", "pourquoi dacia c'est pas cher", "c'est quoi un modèle rare",
        "kifach katcalculi taman", "kifach kat3ref taman", "mnin jbti had l2ar9am", "wach nta d9i9 ?",
        "chhal kat ghlat", "3lach kat3tini fourchette", "wach lkilometrage mohim bzaf", "wach l3am mohim kter",
        "lmazot wla lessence chkoun ghali", "wach automatique ghalya kter", "3lach lalmaniyin ghalyin",
        "3lach dacia rkhissa", "wach lmdina katbdl chi haja f taman", "chno homa l3awamil dyal taman",
        "chno li kaykhli tomobil tghla", "chno li kaykhli tomobil trkhas", "machine learning kifach khdam",
        "كيفاش كتحسب الثمن؟", "منين جبتي هاد الأرقام؟", "علاش الأوتوماتيك غالية؟", "شنو اللي كيأثر على الثمن؟",
        "واش العام مهم كثر من الكيلومترات؟", "شحال كتغلط فالتقدير؟", "علاش كتعطيني فورشيت؟",
    ],
    "unknown": [
        "quelle heure est il", "il fait beau aujourd'hui ?", "tu aimes le foot ?", "qui a gagné le match ?",
        "donne moi une recette de tajine", "c'est quoi la capitale du japon", "traduis bonjour en anglais",
        "je veux réserver un hôtel", "quel est le prix du bitcoin", "achète moi un billet d'avion",
        "tu peux coder un site web ?", "parle moi de l'histoire du maroc", "comment perdre du poids",
        "je cherche du travail", "combien coûte un appartement à casa", "vends tu des motos ?",
        "chno tayba lyoum", "fin nmchi f l3otla", "chkoun ghadi yrbe7 lkas", "3tini chi nokta",
        "bghit nchri telephone", "chhal taman dyal lhwatf", "fin kayn sbitar", "kifach nkhdem visa",
        "wach kayn chta ghedda", "dir lia chi tswira", "bghit n9ra lnglizia", "3awni f lbac", "lkra dyal lbare7",
        "chno rayk f siyasa", "bghit nkri dar", "taman dyal lhem", "شنو الجو اليوم؟", "عطيني نكتة",
        "شكون ربح الماتش؟", "بغيت نكري دار فكازا", "شحال ثمن الحولي؟", "فين كاين شي سبيطار؟",
        "asdfgh", "ok", "hmm", "lol", "???", "test", "1234",
    ],
    "budget_search": [
        "3andi 8 mlyon", "3ndi 120 alf", "budget dyali 15 mlyon", "3andi ghir 5 mlyon", "3andi 90 alf derham",
        "bghit tomobil ma tfoutch 10 mlyon", "chi tomobil b 7 mlyon", "chno kayn b 6 mlyon", "ach nchri b 100 alf",
        "chno tnsa7ni b 12 mlyon", "chno ban lik b 9 mlyon", "wach kayna chi tomobil mzyana b 4 mlyon",
        "bghit diesel b 13 mlyon", "bghit automatique b 20 mlyon", "chi tomobil l khdma b 8 mlyon",
        "j'ai 80000 dh", "j'ai un budget de 65000 dh", "budget 150k", "max 100000 dh", "pas plus de 70 000 dh",
        "que puis-je acheter avec 90k", "voiture à moins de 50 000 dh", "une bonne voiture pour 110 000 dh",
        "conseille moi une voiture pour 85 000 dh", "quelle voiture fiable pour 120k", "une diesel pour 95 000 dh",
        "une automatique pour 180 000 dh max", "voiture pas chère et fiable", "je cherche une voiture pour aller au travail",
        "je veux une voiture, j'ai 9 millions de centimes", "quelles options avec 60 000 dirhams",
        "propose moi des voitures dans mon budget", "aide moi à trouver une voiture", "je cherche une voiture d'occasion",
        "bghit nchri tomobil", "bghit tomobil", "ana baghi tomobil mosta3mla", "9elleb lia 3la tomobil",
        "عندي 8 مليون شنو نشري", "بغيت طوموبيل ب 10 مليون", "شنو كاين ب 6 مليون؟", "بغيت طوموبيل مستعملة",
        "عندي 90 الف درهم", "بغيت ديزيل ب 12 مليون", "قلب ليا على طوموبيل مزيانة", "الميزانية ديالي 15 مليون",
    ],
    "evaluate_listing": [
        "wach had lprix mzyan", "wach taman m3a9oul", "wach nchriha wla la", "nakhodha wla la", "nchriha ?",
        "wach ghalya", "wach rkhissa bzaf", "wach hadi affaire", "wach fiha chi blan", "chno ban lik f had l'annonce",
        "l9it annonce f avito", "kayna wa7da f avito", "wahed bghi ybi3 lia", "sahbi baghi ybi3 lia tomobilto",
        "lbayaa talb", "talb fiha", "kaytlob fiha", "c'est un bon prix ?", "c'est une arnaque ?", "j'achète ou pas ?",
        "je prends ?", "ça vaut le coup ?", "bon plan ?", "le prix est correct ?", "c'est trop cher ?",
        "j'ai vu une annonce sur avito", "un ami me vend sa voiture", "le vendeur veut", "il demande", "prix demandé",
        "tu peux vérifier cette annonce ?", "analyse cette annonce", "donne moi ton avis sur cette offre",
        "واش هاد الثمن مزيان؟", "واش نشريها؟", "واش غالية؟", "لقيت إعلان فأفيتو", "البياع طالب فيها", "كيطلب فيها",
        "واش هادي فرصة؟", "نشريها ولا لا؟",
    ],
    "predict_price": [
        "chhal tswa", "ch7al tswa", "shhal tswa", "chhal kadir", "chhal katswa", "b chhal nbi3ha", "b ch7al tbi3",
        "chhal ghadi njib fiha", "chhal tjib", "taman dyalha chhal", "chno taman dyal", "bghit n3ref taman dyal",
        "chhal taman dyal tomobil dyali", "chhal ybi3ouha f souk", "ch7al kayswaw", "combien ça vaut",
        "elle vaut combien", "quel est son prix", "prix d'une", "valeur d'une", "estimation de prix", "estime le prix",
        "combien je peux la vendre", "à quel prix vendre", "quel prix demander pour ma voiture", "cote de ma voiture",
        "je veux vendre ma voiture, quel prix", "prix moyen d'une", "combien coûte une", "tu peux estimer ma voiture ?",
        "شحال تسوى", "شحال كتسوى", "بشحال نبيعها", "شحال تجيب", "شنو الثمن ديال", "بغيت نعرف الثمن ديال",
        "شحال ثمن", "بغيت نبيع طوموبيلتي بشحال",
    ],
    "compare_cars": [
        "chkoun ahsan", "achmen wahda ahsan", "chno ahsan fihom", "ach nakhod fihom", "mhayer bin jouj",
        "mtrdd bin jouj tomobilat", "wa7da wla lokhra", "9arenhom liya", "ach lfar9 binathom", "chkoun li ahsan l lfamilia",
        "laquelle choisir", "laquelle est la plus fiable", "laquelle prendre", "j'hésite entre deux modèles",
        "comparaison entre deux voitures", "match entre deux voitures", "compare les deux", "laquelle tu prendrais",
        "laquelle consomme moins", "laquelle se revend mieux", "plutôt l'une ou l'autre ?", "duel de voitures",
        "شكون حسن فيهم؟", "اشمن وحدة حسن؟", "محير بين جوج", "قارنهم ليا", "شنو الفرق بيناتهم؟", "وحدة ولا الاخرى؟",
    ],
    "depreciation": [
        "katn9ss bzaf ?", "kat9ss f taman ?", "katkhser bzaf mn ba3d ?", "katb9a f taman ?", "katbi3 mzyan mn ba3d ?",
        "chhal katn9ss kol 3am", "chhal ghatswa mn ba3d 5 snin", "ila bghit nbi3ha mn ba3d", "wach katkhser f l3awda",
        "taman dyal l3awda chhal", "wach rbe7 ila chritha w bi3tha", "chhal ghanekhser ila bi3tha",
        "perd combien par an", "elle perd de la valeur ?", "elle garde sa valeur ?", "valeur dans 5 ans",
        "combien elle vaudra plus tard", "décote annuelle", "dépréciation par an", "taux de décote", "valeur de revente plus tard",
        "c'est un bon placement ?", "je vais perdre combien à la revente", "quelles voitures se revendent bien",
        "quelles marques gardent leur valeur", "est-ce qu'elle se dévalue vite",
        "كتنقص بزاف؟", "كتخسر فالثمن؟", "شحال كتنقص كل عام؟", "شحال غاتسوى من بعد 5 سنين؟", "واش كتبيع مزيان من بعد؟",
        "شحال غانخسر إلا بعتها؟", "ثمن العودة",
    ],
    "best_city": [
        "fin rkhassa", "fin nchriha rkhissa", "f ina mdina rkhas", "fin kaynin bzaf dyalha", "fin nl9a bzaf d les annonces",
        "f casa wla f rabat rkhas", "wach f tanja rkhas", "wach f lchmal rkhas", "f janoub rkhas wla ghla",
        "nmchi nchri mn tanja ?", "ina mdina fiha taman mzyan", "fin taman mzyan",
        "où acheter moins cher", "quelle ville est la moins chère", "dans quelle ville acheter", "ville la plus intéressante",
        "c'est moins cher à casa ?", "c'est moins cher dans le nord ?", "tanger ou casa pour acheter ?",
        "où trouver le plus de choix", "dans quelle région les prix sont bas", "ça vaut le coup d'aller à tanger ?",
        "les prix à marrakech sont plus bas ?", "comparer les prix par ville",
        "فين رخيصة؟", "فاينا مدينة رخاص؟", "واش فطنجة رخاص؟", "فين نلقى بزاف ديال الإعلانات؟", "كازا ولا الرباط فين رخص؟",
        "نمشي نشري من طنجة؟",
    ],
}

# Templates (French + Darija) with MORE_CARS ------------------------------------------------------
TEMPLATES = {
    "evaluate_listing": [
        "{car} {year} {km} {price} avis ?", "{car} {year} a {price} bon deal ?", "{car} {year} {price} c'est ok ?",
        "{car} {year} f {price} nakhodha ?", "{car} {year} b {price} m3a9oula ?", "kayna {car} {year} b {price}",
        "lbayaa talb {price} f {car} {year}", "on me vend une {car} {year} pour {price}", "{car} de {year} a {price}, j'y vais ?",
        "le vendeur veut {price} pour sa {car} {year}", "annonce {car} {year} {km} prix {price}",
        "{price} pour une {car} {year} c'est trop ?", "sa7bi baghi ybi3 lia {car} {year} b {price}",
    ],
    "predict_price": [
        "prix {car} {year}", "{car} {year} combien ?", "{car} {year} ch7al", "taman {car} {year}", "cote {car} {year}",
        "estimation {car} {year} {km}", "ma {car} {year} vaut combien", "à combien vendre ma {car} {year}",
        "b chhal nbi3 {car} dyali {year}", "{car} {year} chhal tswa f souk", "chhal katswa {car} {year} lyoum",
    ],
    "budget_search": [
        "{budget} quelle voiture", "j'ai {budget} je prends quoi", "avec {budget} on peut avoir quoi",
        "3andi {budget} chno nchri", "b {budget} chno kayn", "ma3andich kter mn {budget}", "budget {budget} max",
        "propose moi une voiture a {budget}", "chi tomobil b {budget} mzyana",
    ],
    "compare_cars": [
        "{car} ou {car2} lequel", "{car} ou {car2} pour une famille", "{car} wla {car2} ahsan", "{car} ola {car2} chno nakhod",
        "{car} vs {car2} fiabilité", "entre {car} et {car2}", "{car} et {car2} laquelle", "{car} wla {car2} f lmazot",
        "plutôt {car} ou {car2} ?", "{car} {year} contre {car2} {year}",
    ],
    "depreciation": [
        "{car} perd combien par an", "{car} garde sa valeur", "décote {car}", "{car} {year} vaudra combien dans 5 ans",
        "{car} katn9ss bzaf ?", "{car} katkhser f taman ?", "{car} katbi3 mzyan mn ba3d ?", "chhal katn9ss {car} kol 3am",
    ],
    "best_city": [
        "{car} moins chère où ?", "où acheter {car}", "{car} pas chère dans quelle ville", "fin rkhissa {car}",
        "{car} rkhissa fin ?", "fin nl9a {car} b taman mzyan", "ina mdina fiha {car} rkhissa", "{car} f tanja wla casa",
    ],
}
AR_TEMPLATES = {
    "evaluate_listing": ["لقيت {car} {year} ب {money}، واش نشريها؟", "{car} {year} ب {money} واش غالية؟",
                         "البياع طالب {money} ف {car} {year}", "{car} {year} ب {money} واش مزيانة؟"],
    "predict_price": ["شحال تسوى {car} {year}؟", "بشحال نبيع {car} {year} ديالي؟", "شنو الثمن ديال {car} {year}؟"],
    "budget_search": ["عندي {money} شنو نشري؟", "بغيت طوموبيل ب {money}", "شنو كاين ب {money}؟"],
    "compare_cars": ["{car} ولا {car2}؟", "شكون حسن {car} ولا {car2}؟", "قارن ليا {car} و {car2}"],
    "depreciation": ["شحال كتنقص {car} فالعام؟", "واش {car} كتخسر بزاف؟", "واش {car} كتبيع مزيان من بعد؟"],
    "best_city": ["فين نشري {car} رخيصة؟", "فاينا مدينة {car} رخيصة؟", "فين نلقى {car} بثمن مزيان؟"],
}
AR_MONEY = ["6 مليون", "8 مليون", "10 مليون", "12 مليون", "15 مليون", "90 الف درهم", "120 الف درهم", "7 ملايين"]
