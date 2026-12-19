"""
build.py — builds the online version of the site (static files only, for GitHub Pages) in dist/.

    python web/build.py

1. exports the three trained models to light NumPy files and checks them against the originals,
2. computes the fixed API answers (catalogue, scores, home page example),
3. copies the site, adding the repository name in front of the addresses.
"""
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

WEB = Path(__file__).resolve().parent
ROOT, DIST = WEB.parent, WEB.parent / "dist"
BASE = "/moroccan-used-cars-ai"
sys.path[:0] = [str(ROOT), str(WEB)]
import app as site                                                                  # noqa: E402  (original models)
import light_models                                                                 # noqa: E402
from chatbot import emotions, templates as T                                        # noqa: E402
from car_price import prepare_features                                              # noqa: E402

plain = lambda o: o.item() if hasattr(o, "item") else list(o)                       # numpy -> JSON


def export_price(bundle):
    raw = json.loads(bytes(bundle["model"].get_booster().save_raw("json")))["learner"]
    cols = {k: [] for k in ("left", "right", "feat", "cond", "default_left", "is_cat")}
    roots, keys, off = [], [], 0
    for t in raw["gradient_booster"]["model"]["trees"]:
        left, right = np.array(t["left_children"]), np.array(t["right_children"])
        roots.append(off)
        cols["left"].append(np.where(left < 0, -1, left + off)); cols["right"].append(np.where(right < 0, -1, right + off))
        cols["feat"].append(t["split_indices"]); cols["cond"].append(t["split_conditions"])
        cols["default_left"].append(t["default_left"]); cols["is_cat"].append(t["split_type"])
        for node, start, size in zip(t["categories_nodes"], t["categories_segments"], t["categories_sizes"]):
            keys += [(node + off) * 2048 + c for c in t["categories"][start:start + size]]
        off += len(left)
    kinds = {"left": np.int32, "right": np.int32, "feat": np.uint8, "cond": np.float32, "default_left": np.uint8, "is_cat": np.uint8}
    base = float(re.sub(r"[\[\]]", "", str(raw["learner_model_param"]["base_score"])))
    info = {k: v for k, v in bundle.items() if k != "model"}
    np.savez_compressed(WEB / "price.npz", **{k: np.concatenate(v).astype(kinds[k]) for k, v in cols.items()}, roots=np.array(roots),
                        cat_keys_delta=np.diff(np.sort(np.array(keys, np.int64)), prepend=0).astype(np.int32), base_score=base,
                        bundle=json.dumps(info, ensure_ascii=False, default=plain))


def export_text(pipe, name):
    vec = [v for _, v in pipe.steps[0][1].transformer_list]
    clf = pipe.steps[-1][1]
    terms = [sorted(v.vocabulary_, key=v.vocabulary_.get) for v in vec]
    np.savez_compressed(WEB / f"{name}.npz", words=json.dumps(terms[0], ensure_ascii=False), chars=json.dumps(terms[1], ensure_ascii=False),
                        idf_words=vec[0].idf_, idf_chars=vec[1].idf_, coef=clf.coef_.astype(np.float32), intercept=clf.intercept_,
                        classes=json.dumps(list(clf.classes_)))


def check_models():
    tools, bundle = site.bot.tools, site.bot.tools.bundle
    light = light_models.load("price_model.joblib")
    cars = tools.data.sample(20_000, random_state=1).copy()
    unknown = cars.head(300).copy(); unknown[["model", "city", "gearbox"]] = "???"; unknown["mileage_km"] = np.nan   # missing values too
    X = prepare_features(pd.concat([cars, unknown], ignore_index=True), bundle["categories"])
    a, b = bundle["model"].predict(X), light["model"].predict(X)
    same = np.mean(np.round(np.exp(a.astype(float)), -2) == np.round(np.exp(b.astype(float)), -2))
    print(f"price   : {len(X)} cars, largest difference {np.abs(a - b).max():.1e} (log price), same displayed price {same:.3%}")
    assert np.abs(a - b).max() < 5e-6 and same > 0.999
    assert {k: light[k] for k in ("residual_quantiles", "median_km_by_age", "model_counts", "median_cv_by_model")} == \
        json.loads(json.dumps({k: bundle[k] for k in ("residual_quantiles", "model_counts", "median_cv_by_model")}, default=plain)) | \
        {"median_km_by_age": {int(k): plain(v) if hasattr(v, "item") else v for k, v in bundle["median_km_by_age"].items()}}
    texts = [t for f in ROOT.glob("*.csv") if f.name.startswith(("intents", "emotions")) for t in pd.read_csv(f)["text"].astype(str)] + ["", "a", "é ?", "مزيان"]
    for name, pipe in (("intent", site.bot.classifier.model), ("emotion", emotions._ml_model())):
        m = light_models.load(f"{name}_model.joblib")
        p, q = pipe.predict_proba(texts), m.predict_proba(texts)
        assert list(m.classes_) == list(pipe.classes_)
        print(f"{name:<8}: {len(texts)} messages, largest difference {np.abs(p - q).max():.1e}, same answer {np.mean(p.argmax(1) == q.argmax(1)):.2%}")
        assert np.abs(p - q).max() < 1e-5 and (p.argmax(1) == q.argmax(1)).all()


def engine_zip(out):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted((ROOT / "chatbot").glob("*.py")):
            if f.name not in ("make_intents.py", "make_emotions.py", "more_intents.py"):
                z.write(f, f"chatbot/{f.name}")
        for f in ("car_price.py", "cars_clean.csv", "intents.csv"):
            z.write(ROOT / f, f)
        for f in ("engine.py", "light_models.py", "price.npz", "intent.npz", "emotion.npz"):
            z.write(WEB / f, f)
        for n in ("price", "intent", "emotion"):                                    # the code checks that these files exist
            z.writestr(f"models/{n}_model.joblib", "see light_models.py")


def rebase(text):
    text = re.sub(r"""(["'`(])/(static|figures)/""", rf"\1{BASE}/\2/", text)
    text = re.sub(r"""(["'`])/(verifier|chat|a-propos)(?=["'`?#])""", rf"\1{BASE}/\2", text)
    return text.replace('href="/"', f'href="{BASE}/"')


def build_site():
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(ROOT / "static", DIST / "static", ignore=shutil.ignore_patterns("pages", "preview.html", "hassan*"))
    shutil.copytree(ROOT / "figures", DIST / "figures", ignore=shutil.ignore_patterns("*.csv"))
    (DIST / "web").mkdir(); (DIST / "data").mkdir()
    for f in ("bridge.js", "worker.js"):
        shutil.copy(WEB / f, DIST / "web" / f)
    engine_zip(DIST / "web" / "engine.zip")

    for f in [*(DIST / "static/js").glob("*.js"), *(DIST / "static/css").glob("*.css")]:
        s = rebase(f.read_text(encoding="utf-8"))
        if f.name == "common.js":                                                   # menu: which page is the current one?
            s2 = s.replace('{ href: "/", label: "Accueil"', f'{{ href: "{BASE}/", label: "Accueil"').replace(
                'location.pathname.replace(/\\/$/, "") || "/"', 'location.pathname.replace(/\\.html$/, "").replace(/\\/index$/, "/")')
            assert s2.count(f'href: "{BASE}/", label') == 1 and "index$/" in s2
            s = s2
        f.write_text(s, encoding="utf-8", newline="\n")
    for f in (ROOT / "static/pages").glob("[!_]*.html"):
        s = rebase(f.read_text(encoding="utf-8"))
        s, n = re.subn(r"(<head>)", rf'\1\n  <script src="{BASE}/web/bridge.js"></script>', s, count=1)
        assert n == 1
        (DIST / f.name).write_text(s, encoding="utf-8", newline="\n")
    (DIST / ".nojekyll").touch()

    dump = lambda name, d: (DIST / "data" / name).write_text(json.dumps(d, ensure_ascii=False, default=plain), encoding="utf-8")
    about = site.about()
    for fig in about["figures"]:
        fig["url"] = BASE + fig["url"]
    dump("about.json", about); dump("catalog.json", site.catalog())
    body = {"brand": "Volkswagen", "model": "GOLF 7", "year": 2016, "mileage_km": 180000, "fuel": "Diesel", "gearbox": "Manual", "asking_price": 150000}
    assert all(re.search(rf'{k}: "?{v}"?', (ROOT / "static/js/page-home.js").read_text(encoding="utf-8")) for k, v in body.items())
    dump("example.json", {"body": body, "reply": site.evaluate(site.ListingIn(**body))})
    left = [f"{f.name}: {m}" for f in DIST.rglob("*") if f.suffix in (".js", ".css", ".html") and "vendor" not in f.parts
            for m in re.findall(r"""["'`(]/(?:static|figures|chat|verifier|a-propos)[^"'`)]*|href="/"|src="/(?!moroccan)""", f.read_text(encoding="utf-8"))]
    assert not left, left
    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"dist/   : {size / 2**20:.1f} MB, engine.zip {(DIST / 'web/engine.zip').stat().st_size / 2**20:.1f} MB")


if __name__ == "__main__":
    export_price(site.bot.tools.bundle)
    export_text(site.bot.classifier.model, "intent"); export_text(emotions._ml_model(), "emotion")
    check_models()
    build_site()
