"""
darija.py — everything the bot says in Moroccan Darija, in Latin letters ("chhal") or Arabic script ("شحال").

Same principle as templates.py (French): the sentences are written by hand and only the NUMBERS come from the
tools. No language model writes the answer, so it is instant and no price can be invented or changed.
Each text is a pair  _("latin", "عربية")  : to correct a sentence, edit it here in both scripts.
"""
import random

from . import templates as FR
from .emotions import OPENERS, negotiation_plan
from .text_utils import display_name
from .tools import SUSPICIOUS_LOW, VERY_HIGH_KM, VERY_OLD_AGE

NBSP = "\u00a0"                       # keeps "159 300" in the right order inside a right-to-left sentence
CITY_AR = {"Casablanca": "الدار البيضاء", "Rabat": "الرباط", "Salé": "سلا", "Marrakech": "مراكش", "Fès": "فاس", "Meknès": "مكناس",
           "Tanger": "طنجة", "Tétouan": "تطوان", "Agadir": "أكادير", "Oujda": "وجدة", "Kénitra": "القنيطرة", "El Jadida": "الجديدة",
           "Temara": "تمارة", "Mohammedia": "المحمدية", "Safi": "آسفي", "Béni Mellal": "بني ملال", "Nador": "الناظور",
           "Khouribga": "خريبكة", "Settat": "سطات", "Laâyoune": "العيون", "Berrechid": "برشيد", "Khemisset": "الخميسات"}


class Darija:
    display_name = staticmethod(display_name)
    car_label = staticmethod(FR.car_label)

    def __init__(self, arabic: bool):
        self.ar = arabic
        _ = self._
        self.DISCLAIMER = _("*Hadi ghir nasi7a mbniya 3la ~73 000 annonce maghribiya dyal 2024, machi damana. "
                            "Dima khelli chi mikanisyan ychouf tomobil, w t2ekked mn lwra9.*",
                            "*هادي غير نصيحة مبنية على ~73\u00a0000 إعلان مغربي ديال 2024، ماشي ضمانة. "
                            "ديما خلي شي ميكانيسيان يشوف الطوموبيل، وتأكد من الوراق.*")
        self.CAPABILITIES = _(
            "N9der :\n"
            "• n3tik **taman** dyal chi tomobil (b7al : « chhal tswa clio 4 2017 ? »)\n"
            "• nchouf lik **chi annonce** (b7al : « golf 7 2016, 180 alf km b 15 mlyon, wach nchriha ? »)\n"
            "• n9tare7 3lik **tomobilat 3la 9ed lbudget** (b7al : « bghit tomobil l l3ayla b 12 mlyon »)\n"
            "• n9aren **jouj tomobilat** (b7al : « logan wla sandero 2018 ? »)\n"
            "• n9ol lik **chhal katn9ss f l3am** (b7al : « chhal katn9ss golf 7 f l3am ? »)\n"
            "• n9ol lik **f ina mdina rkhissa** (b7al : « fin nchri duster rkhissa ? »)",
            "نقدر:\n"
            "• نعطيك **الثمن** ديال شي طوموبيل (بحال: «شحال تسوى كليو 2017؟»)\n"
            "• نشوف ليك **شي إعلان** (بحال: «غولف 7 2016 ب 15 مليون، واش نشريها؟»)\n"
            "• نقترح عليك **طوموبيلات على قد الميزانية** (بحال: «بغيت طوموبيل للعايلة ب 12 مليون»)\n"
            "• نقارن **جوج طوموبيلات** (بحال: «لوغان ولا سانديرو؟»)\n"
            "• نقول ليك **شحال كتنقص فالعام** (بحال: «شحال كتنقص غولف 7 فالعام؟»)\n"
            "• نقول ليك **فاينا مدينة رخيصة** (بحال: «فين نشري داستر رخيصة؟»)")
        self.RESET = _("Safi, n3awdo mn lowel. Ina tomobil bghiti nchoufo ?", "صافي، نعاودو من الأول. اينا طوموبيل بغيتي نشوفو؟")
        self.NO_BRAND = _("Wakha, ay marka. ", "واخا، أي ماركة. ")
        self.NOTED = _("Safi, 9eyyedtha. ", "صافي، قيدتها. ")
        self.NO_CAR = _("Ma 3reftch had tomobil. ", "ما عرفتش هاد الطوموبيل. ")
        self.QUESTIONS = {
            "brand": _("Chno hiya **lmarka** dyal tomobil ? (b7al : Dacia, Renault, Volkswagen…)",
                       "شنو هي **الماركة** ديال الطوموبيل؟ (بحال: Dacia، Renault، Volkswagen…)"),
            "model": _("Ina **modèle** dyal {brand} ? (b7al : {examples})", "اينا **موديل** ديال {brand}؟ (بحال: {examples})"),
            "year": _("{car} dyal ina **3am** ?", "{car} ديال اينا **عام**؟"),
            "mileage_km": _("Chhal fiha d **lkilometrage** ? (b7al : 150 000 km — wla gol « ma3reftch »)",
                            "شحال فيها د **الكيلومتراج**؟ (بحال: 150\u00a0000 كم — ولا كول «ما عرفتش»)"),
            "price": _("B chhal baghi ybi3ha **lbayaa** ? (b7al : 95 000 DH, 95 alf, 9.5 mlyon)",
                       "بشحال باغي يبيعها **البياع**؟ (بحال: 95\u00a0000 درهم، 95 ألف، 9.5 مليون)"),
            "budget": _("Chhal **lbudget** dyalek ? (b7al : 80 000 DH, 80 alf, 8 mlyon)",
                        "شحال **الميزانية** ديالك؟ (بحال: 80\u00a0000 درهم، 80 ألف، 8 مليون)"),
            "car2": _("M3a ina tomobil bghiti n9arnou **{car}** ? (b7al : {examples})", "مع اينا طوموبيل بغيتي نقارنو **{car}**؟ (بحال: {examples})"),
            "compare": _("Chno homa **jouj tomobilat** li bghiti n9aren ? (b7al : « logan wla sandero »)",
                         "شنو هما **جوج طوموبيلات** اللي بغيتي نقارن؟ (بحال: «لوغان ولا سانديرو»)"),
        }
        self.EQ = self._emotional_texts()

    def _(self, latin, arabic):
        return arabic if self.ar else latin

    # ------------------------------------------------------------------ numbers and small words
    def num(self, x):
        return f"{x:,.0f}".replace(",", NBSP if self.ar else " ")

    def mad(self, x):
        return self.num(x) + self._(" DH", " درهم")

    def km(self, x):
        return self.num(x) + self._(" km", " كم")

    def years(self, n):
        if n == 1:
            return self._("1 3am", "1 عام")
        return f"{n} " + (self._("snin", "سنين") if 2 <= n <= 10 else self._("3am", "عام"))

    def city(self, c):
        return CITY_AR.get(c, c) if self.ar else c

    def fuel(self, v):
        return {"Diesel": self._("mazot", "مازوط"), "Petrol": self._("lessence", "ليسانس"), "Hybrid": self._("hybride", "هيبريد"),
                "Electric": self._("b do (électrique)", "كهربائية"), "LPG": self._("gaz", "غاز")}.get(v, v)

    def gear(self, v):
        return {"Manual": self._("manuelle", "مانيال"), "Automatic": self._("automatique", "أوتوماتيك")}.get(v, v)

    def usage(self, v):
        return {"famille": self._("l l3ayla", "للعايلة"), "ville": self._("l lmdina", "للمدينة"), "suv": "SUV / 4x4",
                "economique": self._("ma katakolch bzaf", "اقتصادية"), "luxe": self._("fakhma", "فخمة"),
                "premiere": self._("awel tomobil", "أول طوموبيل")}[v]

    def _assumed(self, car):
        if not car.get("model_assumed"):
            return ""
        m = display_name(car["model"])
        return "\n" + self._(f"_(Fhemt belli hiya **{m}** ; ila kant chi version khra, goulha liya.)_",
                             f"_(فهمت بلي هي **{m}**؛ إلا كانت شي نسخة أخرى، كولها ليا.)_")

    # ------------------------------------------------------------------ simple answers
    def greeting(self, with_capabilities=True):
        t = random.choice([
            self._("Salam ! Ana **Moroccan Used Cars AI**, kan3awnek f chra tomobil mosta3mala f lmaghrib.",
                   "سلام! أنا **Moroccan Used Cars AI**، كنعاونك فشرا طوموبيل مستعملة فالمغرب."),
            self._("Ahlan ! Hna **Moroccan Used Cars AI**. Nchoufo m3a ba3d wach taman m3a9oul.",
                   "أهلا! هنا **Moroccan Used Cars AI**. نشوفو مع بعض واش الثمن معقول.")])
        return t + ("\n\n" + self.CAPABILITIES if with_capabilities else "")

    def thanks(self):
        return random.choice([
            self._("Bla jmil ! Ila 3endek chi tomobil khra, ana hna.", "بلا جميل! إلا عندك شي طوموبيل أخرى، أنا هنا."),
            self._("Mer7ba bik ! Lah yjib lik chi tomobil mzyana.", "مرحبا بيك! الله يجيب ليك شي طوموبيل مزيانة.")])

    def unknown(self):
        return self._("Sma7 liya, ma fhemtch mzyan. Ana kanhder ghir 3la tomobilat mosta3mala.",
                      "سمح ليا، ما فهمتش مزيان. أنا كنهضر غير على الطوموبيلات المستعملة.") + "\n\n" + self.CAPABILITIES

    def explain(self, i):
        n, pct = self.num(i["n_train"]), f"{i['value_10y']:.0%}"
        err, med = self.mad(i["mae"]), f"{i['median_err']:.0f} %"
        return self._(
            "**Kifach kan7seb taman ?**\n"
            f"Kankhdem b wa7ed lmodèle dyal machine learning (**XGBoost**), t3ellem mn **{n} annonce** maghribiya dyal 2024 (dataset MUCars-2024).\n\n"
            "**Chno li kaybeddel taman** (b ttertib) :\n"
            f"• **L3am dyal tomobil** : hada howa lmohim. Tomobil 3endha 10 snin katswa ta9riban **{pct}** mn taman dyal wa7da 3endha 1 3am.\n"
            "• **Lmodèle w lmarka** : Range Rover machi b7al Logan.\n"
            "• **La boîte** : l'automatique ghalya kter.\n"
            "• **Lmazot wla lessence, w lkilometrage** : kter kilometrat = taman 9el.\n"
            "• Lmdina, 3adad lbiban wla « première main » kaybeddlo taman ghir chwiya.\n\n"
            f"**Chhal kanghlet ?** F lmo3eddel **{err}** ; w f ness dyal tomobilat, lghalat 9el mn **{med}**. "
            "Dakchi 3lach dima kan3tik **mnin l fin** kaykoun taman, w kankoun 9el di99a m3a lmodèlat li 9lal.",
            "**كيفاش كنحسب الثمن؟**\n"
            f"كنخدم بواحد الموديل ديال machine learning (**XGBoost**)، تعلم من **{n} إعلان** مغربي ديال 2024 (dataset MUCars-2024).\n\n"
            "**شنو اللي كيبدل الثمن** (بالترتيب):\n"
            f"• **العام ديال الطوموبيل**: هادا هو المهم. طوموبيل عندها 10 سنين كتسوى تقريبا **{pct}** من الثمن ديال وحدة عندها 1 عام.\n"
            "• **الموديل والماركة**: Range Rover ماشي بحال Logan.\n"
            "• **البواط**: الأوتوماتيك غالية كثر.\n"
            "• **المازوط ولا ليسانس، والكيلومتراج**: كثر كيلومترات = ثمن قل.\n"
            "• المدينة، عدد البيبان ولا «première main» كيبدلو الثمن غير شوية.\n\n"
            f"**شحال كنغلط؟** فالمعدل **{err}**؛ وفنص ديال الطوموبيلات، الغلط قل من **{med}**. "
            "داكشي علاش ديما كنعطيك **منين لفين** كيكون الثمن، وكنكون قل دقة مع الموديلات القلال.")

    # ------------------------------------------------------------------ answers of the tools
    def prediction(self, car, r):
        u, n, low, high = r["car_used"], r["n_similar_listings"], self.mad(r["low"]), self.mad(r["high"])
        rel = {"bonne": self._("mzyana", "مزيانة"), "moyenne": self._("metwasta", "متوسطة"),
               "faible": self._("d3ifa (modèle 9lil)", "ضعيفة (موديل قليل)")}[r["reliability"]]
        t = self._(
            f"**Taman m3a9oul : {self.mad(r['fair_price'])}** l {self.car_label(car)}\n"
            f"• Taman 3adatan kaykoun : **mn {low} l {high}**\n"
            f"• 7sebt 3la : {self.km(u['mileage_km'])} · {self.fuel(u['fuel'])} · {self.gear(u['gearbox'])}\n"
            f"• Ti9a f had taman : {rel} ({n} annonce dyal had lmodèle)",
            f"**الثمن المعقول: {self.mad(r['fair_price'])}** ل {self.car_label(car)}\n"
            f"• الثمن عادة كيكون: **من {low} ل {high}**\n"
            f"• حسبت على: {self.km(u['mileage_km'])} · {self.fuel(u['fuel'])} · {self.gear(u['gearbox'])}\n"
            f"• الثقة فهاد الثمن: {rel} ({n} إعلان ديال هاد الموديل)")
        if not car.get("mileage_km"):
            t += "\n" + self._("• Ma 3titinich lkilometrage : 7sebt b dakchi li 3adi l had l3am.",
                               "• ما عطيتينيش الكيلومتراج: حسبت بداكشي اللي عادي لهاد العام.")
        return t + self._assumed(car) + "\n\n" + self._(
            "L9iti chi annonce dyalha ? Gol liya **b chhal baghi ybi3ha** w n9ol lik wach mzyana.",
            "لقيتي شي إعلان ديالها؟ كول ليا **بشحال باغي يبيعها** ونقول ليك واش مزيانة.") + "\n\n" + self.DISCLAIMER

    def evaluation(self, car, r):
        u, diff, fair = r["car_used"], f"{abs(r['diff_pct']):.0f} %", self.mad(r["fair_price"])
        dec, verdict, above = r["decision"], r["verdict"], r["diff_pct"] >= 0
        decision = {"Acheter": self._("CHRIHA", "شريها"), "Négocier": self._("TFAWED 3LA TAMAN", "تفاوض على الثمن"),
                    "Ne pas acheter": self._("MA TCHRIHACH", "ما تشريهاش")}[dec]
        word = {"Bonne affaire": self._("hamza mzyana", "همزة مزيانة"), "Prix correct": self._("taman m3a9oul", "ثمن معقول"),
                "Trop cher": self._("ghalya bzaf", "غالية بزاف")}[verdict]
        lines = [self._(f"**Nasi7ti : {decision}**", f"**نصيحتي: {decision}**"),
                 self._(f"Taman : **{word}** l {self.car_label(car)} b {self.mad(r['asking_price'])}",
                        f"الثمن: **{word}** ل {self.car_label(car)} ب {self.mad(r['asking_price'])}"),
                 self._(f"Taman m3a9oul : **{fair}**", f"الثمن المعقول: **{fair}**"),
                 "", self._("**3lach ?**", "**علاش؟**"),
                 self._(f"• Lbayaa talb {diff} {'kter' if above else '9el'} mn taman m3a9oul.",
                        f"• البياع طالب {diff} {'كثر' if above else 'قل'} من الثمن المعقول."),
                 self._(f"• 80 % dyal tomobilat b7alha kaytba3o bin {self.mad(r['low'])} w {self.mad(r['high'])}.",
                        f"• 80 % ديال الطوموبيلات بحالها كيتباعو بين {self.mad(r['low'])} و {self.mad(r['high'])}.")]
        notes, risky = [], False                          # same rules as tools.evaluate_listing, said in Darija
        n, km, age = r["n_similar_listings"], u["mileage_km"], u["age"]
        if r["reliability"] != "bonne":
            notes.append(self._(f"Modèle 9lil ({n} annonce) : had taman ta9ribi.", f"موديل قليل ({n} إعلان): هاد الثمن تقريبي."))
        if km >= VERY_HIGH_KM:
            risky = True
            notes.append(self._(f"Fiha bzaf d lkilometrage ({self.km(km)}) : dir f 7sabek lmasarif (embrayage, distribution, suspension).",
                                f"فيها بزاف د الكيلومتراج ({self.km(km)}): دير فحسابك المصاريف (لومبرياج، ديستريبيسيون، سيسبونسيون)."))
        if "low_km" in r["risk_codes"]:
            risky = True
            notes.append(self._("Lkilometrage 9lil bzaf 3la l3mer dyalha : t2ekked belli 7a9i9i (carnet d'entretien, visite technique).",
                                "الكيلومتراج قليل بزاف على العمر ديالها: تأكد بلي حقيقي (كارني ديال الصيانة، الفيزيت تيكنيك)."))
        if age >= VERY_OLD_AGE:
            risky = True
            notes.append(self._(f"Tomobil 9dima bzaf ({self.years(age)}) : chouf lpyassat, l7ala w ssalama.",
                                f"طوموبيل قديمة بزاف ({self.years(age)}): شوف البياسات، الحالة والسلامة."))
        if r["asking_price"] < SUSPICIOUS_LOW * r["low"]:
            risky = True
            notes.append(self._("Taman 9lil bzaf bach ykoun 3adi : 7di rassek mn nnasb, mn chi accident mkhebbi wla wra9 ma mgaddinch "
                                "(dédouanement, vignette, carte grise).",
                                "الثمن قليل بزاف باش يكون عادي: حضي راسك من النصب، من شي كسيدة مخبية ولا وراق ما مكادينش "
                                "(الديوانة، لافينييت، لاكارط كريز)."))
        if not car.get("mileage_km"):
            notes.append(self._(f"Ma 3titinich lkilometrage : 7sebt b {self.km(km)}, li 3adi l had l3mer.",
                                f"ما عطيتينيش الكيلومتراج: حسبت ب {self.km(km)}، اللي عادي لهاد العمر."))
        if dec == "Négocier" and (verdict == "Trop cher" or not risky):
            lines.append(self._(f"• 7awel tnzel taman 7ta l {fair}.", f"• حاول تنزل الثمن حتى ل {fair}."))
        if dec == "Négocier" and verdict != "Trop cher" and risky:
            lines.append(self._("• Taman mzyan, walakin chouf nno9at li lte7t : khass tchoufha mzyan w tfawed.",
                                "• الثمن مزيان، ولكن شوف النقط اللي لتحت: خاص تشوفها مزيان وتفاوض."))
        if notes:
            lines += ["", self._("**Rod lbal**", "**رد البال**")] + ["• " + x for x in notes]
        return "\n".join(lines) + self._assumed(car) + "\n\n" + self.DISCLAIMER

    def budget(self, res):
        b, f = self.mad(res["budget"]), res["filters"]
        if not res["options"]:
            return self._(f"B **{b}** ma l9itch bzaf d les annonces b had chorot. Zid chwiya f lbudget, wla 7eyyed chi chart (mazot, boîte, marka).",
                          f"ب **{b}** ما لقيتش بزاف د الإعلانات بهاد الشروط. زيد شوية فالميزانية، ولا حيد شي شرط (المازوط، البواط، الماركة).")
        chosen = [self.fuel(f["fuel"])] if f.get("fuel") else []
        chosen += [self.gear(f["gearbox"])] if f.get("gearbox") else []
        chosen += [display_name(f["brand"])] if f.get("brand") else []
        chosen += [self.usage(f["usage"])] if f.get("usage") else []
        what = f" ({self._(', ', '، ').join(chosen)})" if chosen else ""
        lines = [self._(f"B **{b}**{what}, t9der tl9a tomobil dyal **{res['typical_year']}** ta9riban. Chi afkar :",
                        f"ب **{b}**{what}، تقدر تلقى طوموبيل ديال **{res['typical_year']}** تقريبا. شي أفكار:")]
        lines += [f"• **{o['brand']} {o['model']} {o['year']}** — {self.mad(o['median_price'])} ({o['n_listings']} {self._('annonce', 'إعلان')})"
                  for o in res["options"]]
        lines.append("\n" + self._("Tomobilat li kaynin bzaf (Dacia, Renault, Peugeot, VW…) sahel tbi3hom mn ba3d, w lpyassat dyalhom rkhas.",
                                   "الطوموبيلات اللي كاينين بزاف (Dacia، Renault، Peugeot، VW…) ساهل تبيعهم من بعد، والبياسات ديالهم رخاص."))
        if not (f.get("fuel") or f.get("gearbox")):
            lines.append(self._("Gol liya wach bghiti **mazot wla lessence**, **manuelle wla automatique**. "
                                "W mnin tl9a chi annonce, sift'ha liya nchouf taman !",
                                "كول ليا واش بغيتي **مازوط ولا ليسانس**، **مانيال ولا أوتوماتيك**. ومنين تلقى شي إعلان، صيفطو ليا نشوف الثمن!"))
        return "\n".join(lines) + "\n\n" + self.DISCLAIMER

    def comparison(self, r):
        a, b = r["cars"]
        names = [f"{c['brand']} {c['model']}" for c in (a, b)]
        year = f"{r['year']}" + (self._(" (l3am li kayn bzaf)", " (العام اللي كاين بزاف)") if r["year_assumed"] else "")
        lines = [self._(f"**{names[0]} wla {names[1]} ?** — dyal {year}", f"**{names[0]} ولا {names[1]}؟** — ديال {year}"), ""]
        for c, n in zip((a, b), names):
            lines.append(self._(f"• **{n}** : taman m3a9oul **{self.mad(c['price'])}** · katn9ss **{c['rate_per_year']:.1f} %** f l3am · "
                                f"{c['n_listings']} annonce",
                                f"• **{n}**: الثمن المعقول **{self.mad(c['price'])}** · كتنقص **{c['rate_per_year']:.1f} %** فالعام · "
                                f"{c['n_listings']} إعلان"))
        lines += ["", self._("**Lkhoulassa**", "**الخلاصة**"),
                  self._(f"• Li rkhissa : **{names[r['cheaper']]}** (lfer9 {r['price_diff_pct']:.0f} %).",
                         f"• اللي رخيصة: **{names[r['cheaper']]}** (الفرق {r['price_diff_pct']:.0f} %)."),
                  self._(f"• Li katb9a 3la taman dyalha : **{names[r['keeps_value']]}**.",
                         f"• اللي كتبقى على الثمن ديالها: **{names[r['keeps_value']]}**."),
                  self._(f"• Li kayna bzaf (sahel tbi3ha, pyassat rkhas) : **{names[r['popular']]}**.",
                         f"• اللي كاينة بزاف (ساهل تبيعها، بياسات رخاص): **{names[r['popular']]}**."), "",
                  self._(f"**Ana nakhod {names[r['winner']]}** : hiya li rab7a f had l7wayej kter. Walakin lmohim howa l7ala dyal tomobil : "
                         "sift liya l'annonce nchoufha.",
                         f"**أنا ناخد {names[r['winner']]}**: هي اللي رابحة فهاد الحوايج كثر. ولكن المهم هو الحالة ديال الطوموبيل: "
                         "صيفط ليا الإعلان نشوفو.")]
        return "\n".join(lines) + "\n\n" + self.DISCLAIMER

    def depreciation(self, r):
        name, rate, avg = FR._name(r["car"]), f"{r['rate_per_year']:.1f} %", f"{r['avg_rate_per_year']:.1f} %"
        faster = r["rate_per_year"] > r["avg_rate_per_year"]
        lines = [self._(f"**{name}** katn9ss ta9riban **{rate} f l3am** (bin 1 w 8 snin).",
                        f"**{name}** كتنقص تقريبا **{rate} فالعام** (بين 1 و 8 سنين)."),
                 self._(f"• Lmo3eddel dyal ga3 tomobilat : {avg} f l3am. {name} "
                        + ("katn9ss **kter** mn lokhrin." if faster else "**katb9a 3la taman dyalha** kter mn lokhrin."),
                        f"• المعدل ديال كاع الطوموبيلات: {avg} فالعام. {name} "
                        + ("كتنقص **كثر** من الأخرين." if faster else "**كتبقى على الثمن ديالها** كثر من الأخرين.")),
                 "", self._("**Chhal katswa 3la 7sab l3mer** (b kilometrage 3adi) :", "**شحال كتسوى على حساب العمر** (بكيلومتراج عادي):")]
        lines += [f"• {p['year']} ({self.years(p['age'])}){self._(' ', '')}: {self.mad(p['price'])}"
                  for p in r["curve"] if p["age"] in (1, 3, 5, 8, 10)]
        if r.get("year"):
            now, later, loss = self.mad(r["value_now"]), self.mad(r["value_in_3y"]), f"{r['loss_3y_pct']:.0f} %"
            lines += ["", self._(f"**{name} {r['year']} dyalek** katswa daba ta9riban **{now}**, w mn hna 3 snin **{later}** (9el b {loss}).",
                                 f"**{name} {r['year']} ديالك** كتسوى دابا تقريبا **{now}**، ومن هنا 3 سنين **{later}** (قل ب {loss}).")]
        if r["n_listings"] < 30:
            lines.append("\n" + self._(f"_Modèle 9lil ({r['n_listings']} annonce) : had l'ar9am ta9ribiya._",
                                       f"_موديل قليل ({r['n_listings']} إعلان): هاد الأرقام تقريبية._"))
        return "\n".join(lines) + "\n\n" + self.DISCLAIMER

    def cities(self, r):
        car = f"{FR._name(r['car'])} {r['year']}"
        note = self._(" (l3am li kayn bzaf)", " (العام اللي كاين بزاف)") if r["year_assumed"] else ""

        def row(c):
            return f"• {self.city(c['city'])}{self._(' ', '')}: {self.mad(c['price'])}"

        lines = [self._(f"**Fin tchri {car} ?**{note} Nefs tomobil, nefs lkilometrage, ghir lmdina li katbeddel.",
                        f"**فين تشري {car}؟**{note} نفس الطوموبيل، نفس الكيلومتراج، غير المدينة اللي كتبدل."), "",
                 self._("**Fin rkhissa** :", "**فين رخيصة**:")] + [row(c) for c in r["cheapest"]]
        lines += ["", self._("**Fin ghalya** :", "**فين غالية**:")] + [row(c) for c in r["most_expensive"]]
        lines.append("\n" + self._(f"Lfer9 bin li rkhissa w li ghalya : **{r['spread_pct']:.0f} %**.",
                                   f"الفرق بين الرخيصة والغالية: **{r['spread_pct']:.0f} %**."))
        if r["most_listings"]:
            where = self._(", ", "، ").join(f"{self.city(c['city'])} ({c['n']} {self._('annonce', 'إعلان')})" for c in r["most_listings"])
            lines.append(self._(f"**Fin kaynin bzaf** : {where}.", f"**فين كاينين بزاف**: {where}."))
        lines.append("\n" + self._("_Lmdina katbeddel taman ghir chwiya, l3am w lkilometrage homa lmohim : 7seb 7ta tri9, w chouf tomobil b 3inik._",
                                   "_المدينة كتبدل الثمن غير شوية، العام والكيلومتراج هما المهم: حسب حتى الطريق، وشوف الطوموبيل بعينيك._"))
        return "\n".join(lines) + "\n\n" + self.DISCLAIMER

    # ------------------------------------------------------------------ emotional intelligence (used by emotions.adapt)
    def negotiation(self, r):
        p = {k: self.mad(v) for k, v in negotiation_plan(r).items()}
        return self._(
            "**Kifach tfawed (bla ma tghedeb lbayaa)**\n"
            "• Bda b chi kelma zwina 3la tomobil, w mn ba3d hder 3la **lma39oul** : l3am, lkilometrage, taman d souk.\n"
            f"• F lowel gol : **{p['opening']}** · l'objectif : **{p['target']}** · ma tfoutch **{p['walk_away']}**.\n"
            f"• T9der tgoul : « Tomobil zwina, walakin khassni n7seb 7ta lmasarif. Nkhalsek {p['opening']} daba ila bghiti. »\n"
            "• B9a hani, w ila ma tfahamtouch mchi b 7alek : hadi hiya l9owa dyalek.",
            "**كيفاش تفاوض (بلا ما تغضب البياع)**\n"
            "• بدا بشي كلمة زوينة على الطوموبيل، ومن بعد هضر على **المعقول**: العام، الكيلومتراج، ثمن السوق.\n"
            f"• فالأول كول: **{p['opening']}** · الهدف: **{p['target']}** · ما تفوتش **{p['walk_away']}**.\n"
            f"• تقدر تكول: «الطوموبيل زوينة، ولكن خاصني نحسب حتى المصاريف. نخلصك {p['opening']} دابا إلا بغيتي.»\n"
            "• بقا هاني، وإلا ما تفاهمتوش مشي بحالك: هادي هي القوة ديالك.")

    def _emotional_texts(self):
        _ = self._
        safety = _("**Bach ma ytnsebch 3lik :**\n"
                   "• **3emmrek ma t3ti l3arboun** 9bel ma tchouf tomobil w lwra9.\n"
                   "• Smiya li f **la carte grise** khass tkoun dyal lbayaa ; chouf 7ta **la vignette** w dédouanement.\n"
                   "• 9aren **numéro de châssis** li f la carte grise m3a li mktoub f tomobil.\n"
                   "• Sewwel wach tomobil mazal 3liha **lkridi (gage)**, w t2ekked.\n"
                   "• Jerrebha w choufha 3end **lmikanisyan dyalek**, machi dyal lbayaa.\n"
                   "• Taman **9lil bzaf** ghaliban fkh : sift liya l'annonce n9ol lik wach fiha chi 7aja.",
                   "**باش ما يتنصبش عليك:**\n"
                   "• **عمرك ما تعطي العربون** قبل ما تشوف الطوموبيل والوراق.\n"
                   "• السمية اللي ف**لاكارط كريز** خاص تكون ديال البياع؛ شوف حتى **لافينييت** والديوانة.\n"
                   "• قارن **نمرة الشاسي** اللي فلاكارط كريز مع اللي مكتوبة فالطوموبيل.\n"
                   "• سول واش الطوموبيل مازال عليها **الكريدي**، وتأكد.\n"
                   "• جربها وشوفها عند **الميكانيسيان ديالك**، ماشي ديال البياع.\n"
                   "• الثمن **القليل بزاف** غالبا فخ: صيفط ليا الإعلان نقول ليك واش فيه شي حاجة.")
        steps = _("**5 lmara7il bach tchri awel tomobil :**\n"
                  "1. 7eded **lbudget kaml** : taman + assurance + vignette + mutation + ~5 % l l'entretien.\n"
                  "2. Khtar **modèle li kayn bzaf** (Dacia, Renault, Peugeot, Hyundai…) : pyassat rkhas w sahel tbi3ha.\n"
                  "3. Chouf m3aya wach **taman** dyal l'annonce m3a9oul.\n"
                  "4. Khelli **lmikanisyan** ychoufha, w jerrebha.\n"
                  "5. T2ekked mn **lwra9**, w mn ba3d dir **la mutation** (tbeddel smiya).",
                  "**5 المراحل باش تشري أول طوموبيل:**\n"
                  "1. حدد **الميزانية كاملة**: الثمن + لاسورونس + لافينييت + الميتاسيون + ~5 % للصيانة.\n"
                  "2. ختار **موديل اللي كاين بزاف** (Dacia، Renault، Peugeot، Hyundai…): بياسات رخاص وساهل تبيعها.\n"
                  "3. شوف معايا واش **الثمن** ديال الإعلان معقول.\n"
                  "4. خلي **الميكانيسيان** يشوفها، وجربها.\n"
                  "5. تأكد من **الوراق**، ومن بعد دير **الميتاسيون** (تبدل السمية).")
        cheap = _("B budget sghir, li fihom tti9a homa **tomobilat li kaynin bzaf** : Dacia Logan, Sandero, Renault Clio, Peugeot 206/208, "
                  "Hyundai i10, Kia Picanto, Fiat Palio. Lpyassat rkhas w sahel tbi3hom.",
                  "بميزانية صغيرة، اللي فيهم الثقة هما **الطوموبيلات اللي كاينين بزاف**: Dacia Logan، Sandero، Renault Clio، Peugeot 206/208، "
                  "Hyundai i10، Kia Picanto، Fiat Palio. البياسات رخاص وساهل تبيعهم.")
        examples = _("Hado chi jomal li kanfhem mzyan, khtar li bghiti :\n"
                     "• « chhal tswa clio 2017 ? »\n• « logan 2018, 120 000 km, 9 mlyon, wach nchriha ? »\n"
                     "• « bghit tomobil b 8 mlyon »\n• « logan wla sandero ? »\n"
                     "Wla sir l la page **Vérifier une annonce** : katdir nefs l7aja bla hadra.",
                     "هادو شي جمل اللي كنفهم مزيان، ختار اللي بغيتي:\n"
                     "• «شحال تسوى كليو 2017؟»\n• «لوغان 2018 ب 9 مليون، واش نشريها؟»\n"
                     "• «بغيت طوموبيل ب 8 مليون»\n• «لوغان ولا سانديرو؟»\n"
                     "ولا سير للصفحة **Vérifier une annonce**: كتدير نفس الحاجة بلا هضرة.")
        begin = _("Mnin bghiti nbdaw : **lbudget** dyalek, wla chi **annonce** nchoufha ?",
                  "منين بغيتي نبداو: **الميزانية** ديالك، ولا شي **إعلان** نشوفو؟")
        return {
            "OPENERS": {feeling: {k: t["darija_ar" if self.ar else "darija"] for k in t} for feeling, t in OPENERS.items()},
            "SAFETY": safety, "STEPS": steps, "CHEAP": cheap, "EXAMPLES": examples, "NEGOTIATION": self.negotiation, "COMMA": _(", ", "، "),
            "HELLO": _("Metcherfin, {name} !", "متشرفين، {name}!"), "HELP": _("Kifach n9der n3awnek ?", "كيفاش نقدر نعاونك؟"),
            "LOST": _("Sma7 liya{name}, ma 9dertch nfhem had chi. ", "سمح ليا{name}، ما قدرتش نفهم هاد الشي. "),
            "HONEST_JOY": _("3reft belli 3ejbatek had tomobil, walakin khassni nkoun sari7 m3ak.", "عرفت بلي عجباتك هاد الطوموبيل، ولكن خاصني نكون صريح معاك."),
            "HONEST": _("Khassni nkoun sari7 m3ak :", "خاصني نكون صريح معاك:"),
            "MORE_ADS": _("Ma tfchelch : kaynin bzaf d les annonces khrin. Sift liya li jaya w nchoufha.",
                          "ما تفشلش: كاينين بزاف د الإعلانات أخرين. صيفط ليا اللي جاي ونشوفو."),
            "GOOD_NEWS": _("Khbar zwin !", "خبر زوين!"),
            "URGENT": _("Wakha nta mzrob, khod **30 d9i9a** bach tchoufha mzyan : hadchi li kay7mik mn lmachakil.",
                        "واخا نتا مزروب، خد **30 دقيقة** باش تشوفها مزيان: هادشي اللي كيحميك من المشاكل."),
            "FORM": _("Ila bghiti, la page **Vérifier une annonce** katdir nefs l7aja bla hadra.",
                      "إلا بغيتي، الصفحة **Vérifier une annonce** كتدير نفس الحاجة بلا هضرة."),
            "SUPPORT": {
                "frustration": examples, "scam": safety, "worry": steps + "\n\n" + begin, "beginner": steps + "\n\n" + begin,
                "money_stress": cheap + " " + _("Gol liya chhal **lbudget** dyalek (b7al : « 5 mlyon ») w n9tare7 3lik.",
                                                "كول ليا شحال **الميزانية** ديالك (بحال: «5 مليون») ونقترح عليك."),
                "sadness": _("Lhamza lmzyana katji mnin ma kanzerbouch. Mnin tl9a chi annonce khra, sift'ha liya w nchoufha.",
                             "الهمزة المزيانة كتجي منين ما كنزربوش. منين تلقى شي إعلان آخر، صيفطو ليا ونشوفو."),
                "confusion": _("N9der n3tik taman dyal tomobil, nchouf lik annonce, n9tare7 3lik 3la 7sab lbudget, wla n9aren jouj modèlat. ",
                               "نقدر نعطيك ثمن ديال طوموبيل، نشوف ليك إعلان، نقترح عليك على حساب الميزانية، ولا نقارن جوج موديلات. ") + examples,
                "urgency": _("Sift liya l'annonce daba : **modèle, l3am, lkilometrage w taman**, w njawbek dghya.",
                             "صيفط ليا الإعلان دابا: **الموديل، العام، الكيلومتراج والثمن**، ونجاوبك دغيا."),
                "joy": _("Kifach n9der n3awnek ? Nchouf lik annonce, n3tik taman, wla n9tare7 3lik tomobilat.",
                         "كيفاش نقدر نعاونك؟ نشوف ليك إعلان، نعطيك ثمن، ولا نقترح عليك طوموبيلات."),
            },
        }


VOICES = {"fr": FR, "darija": Darija(arabic=False), "darija_ar": Darija(arabic=True)}


def voice(language: str):
    """The sentences to use for this language: 'fr', 'darija' (Latin letters) or 'darija_ar' (Arabic script)."""
    return VOICES.get(language, FR)
