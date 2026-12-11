"""Dupe finder: match products by their key ingredients (Open Beauty Facts ingredient lists).

1. For every product linked to an Open Beauty Facts page (data/photos.json), fetch its
   ingredient list and quantity once, into data/obf-details.json (only new products after the
   first run; OBF asks for at most ~100 product reads a minute).
2. For each product, find products from OTHER brands in the same category and type whose
   key ingredients (the active ones, plus the first ingredients after water and base
   ingredients) match. Every active ingredient of the product must be in the match.
3. Write data/dupes.json: product id -> [{"id", "score", "shared": [ingredient, ...]}], best first.

Run in GitHub Actions (OBF is reachable there): python scripts/dupes.py
The site words these as "similar key ingredients", never "same formula": an ingredient list
says what is in a product, not how much, so results can differ.
"""
import json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from taxonomy import sub_for

UA = "Butyfy/1.0 (https://butyfy.com)"
DET, OUT = "data/obf-details.json", "data/dupes.json"
MAX_FETCH = int(os.environ.get("DUPES_MAX_FETCH", "8000"))

# Ingredients that are in almost everything (bases, preservatives, thickeners, pH adjusters):
# ignored when matching, so two creams don't "match" just because both contain water and glycerin.
BASE = {x.strip() for x in """water, glycerin, butylene glycol, propylene glycol, propanediol, pentylene glycol,
phenoxyethanol, ethylhexylglycerin, caprylyl glycol, 1,2-hexanediol, hexanediol, sodium benzoate, potassium sorbate,
fragrance, perfume, citric acid, sodium citrate, sodium hydroxide, triethanolamine, tromethamine, carbomer, xanthan gum,
disodium edta, tetrasodium edta, trisodium ethylenediamine disuccinate, sodium chloride, cetearyl alcohol, cetyl alcohol,
stearyl alcohol, glyceryl stearate, peg-100 stearate, dimethicone, cyclopentasiloxane, cyclohexasiloxane, polysorbate 20,
polysorbate 60, polysorbate 80, sodium polyacrylate, acrylates/c10-30 alkyl acrylate crosspolymer, hydroxyethylcellulose,
ammonium acryloyldimethyltaurate/vp copolymer, caprylic/capric triglyceride, isopropyl myristate, mineral oil,
paraffinum liquidum, petrolatum, alcohol, alcohol denat, ethanol, benzyl alcohol, chlorphenesin, methylparaben,
propylparaben, ethylparaben, sorbitan stearate, sorbitan olivate, cetearyl olivate, steareth-2, steareth-21,
ceteareth-20, silica, talc, mica, titanium dioxide, ci 77891, iron oxides, ci 77491, ci 77492, ci 77499, tocopherol,
limonene, linalool, citronellol, geraniol, citral, coumarin, hexyl cinnamal, benzyl salicylate, butylphenyl methylpropional,
sodium laureth sulfate, cocamidopropyl betaine, sodium lauryl sulfate, glycol distearate, polyquaternium-10,
guar hydroxypropyltrimonium chloride, sodium gluconate, glyceryl caprylate, hydroxyacetophenone""".replace("\n", " ").split(", ")} | {"1,2-hexanediol"}

# Active / signature ingredients: if the product has one, a dupe must have it too.
ACTIVES = {
    "niacinamide": ["niacinamide"], "vitamin c": ["ascorbic acid", "ascorbyl glucoside", "sodium ascorbyl phosphate",
    "magnesium ascorbyl phosphate", "ethyl ascorbic acid", "3-o-ethyl ascorbic acid", "tetrahexyldecyl ascorbate"],
    "retinol": ["retinol"], "retinal": ["retinal"], "retinyl": ["retinyl palmitate", "hydroxypinacolone retinoate"],
    "bakuchiol": ["bakuchiol"], "hyaluronic acid": ["sodium hyaluronate", "hyaluronic acid", "hydrolyzed hyaluronic acid"],
    "salicylic acid": ["salicylic acid"], "glycolic acid": ["glycolic acid"], "lactic acid (AHA)": [],
    "mandelic acid": ["mandelic acid"], "azelaic acid": ["azelaic acid"], "benzoyl peroxide": ["benzoyl peroxide"],
    "ceramides": ["ceramide np", "ceramide ap", "ceramide eop", "ceramide ns", "ceramide 3", "ceramide 6 ii", "ceramide 1"],
    "peptides": ["palmitoyl tripeptide-1", "palmitoyl tetrapeptide-7", "acetyl hexapeptide-8", "copper tripeptide-1", "matrixyl"],
    "centella": ["centella asiatica extract", "madecassoside", "asiaticoside", "centella asiatica leaf extract"],
    "snail mucin": ["snail secretion filtrate"], "zinc oxide": ["zinc oxide"], "avobenzone": ["avobenzone", "butyl methoxydibenzoylmethane"],
    "squalane": ["squalane"], "panthenol": ["panthenol"], "allantoin": ["allantoin"], "urea": ["urea"],
    "tranexamic acid": ["tranexamic acid"], "alpha arbutin": ["alpha-arbutin", "arbutin"], "caffeine": ["caffeine"],
    "zinc pca": ["zinc pca"], "ketoconazole": ["ketoconazole"], "pyrithione zinc": ["zinc pyrithione"],
    "argan oil": ["argania spinosa kernel oil"], "shea butter": ["butyrospermum parkii butter", "butyrospermum parkii (shea) butter"],
    "minoxidil": ["minoxidil"], "biotin": ["biotin"], "rosemary oil": ["rosmarinus officinalis leaf oil"],
}
ACT_OF = {i: k for k, v in ACTIVES.items() for i in v}

def clean(txt):
    """Ingredient text -> list of lowercase names in order."""
    t = re.sub(r"\[.*?\]|\*|_|\.$", "", (txt or "").lower())
    t = re.sub(r"^.*?ingredients?\s*:\s*", "", t)
    t = re.sub(r"\(([^()]*)\)", lambda m: "" if re.match(r"\s*(ci \d+|and|nano|\d)", m.group(1)) else f" {m.group(1)}", t)
    out = []
    for x in re.split(r"(?<!\d),|,(?!\d)|;|•|\s/\s", t):
        x = re.sub(r"\s+", " ", x).strip(" .:-")
        if re.fullmatch(r"(aqua|water|eau)([ /()]*(aqua|water|eau))*", x):
            x = "water"
        x = {"aqua": "water", "eau": "water", "water/aqua/eau": "water", "aqua/water": "water", "parfum": "fragrance"}.get(x, x)
        if x and len(x) < 80 and x not in out:
            out.append(x)
    return out

def key_set(ings):
    """Active ingredients (grouped) + the first 12 non-base ingredients, with position weights."""
    acts = {ACT_OF[i] for i in ings if i in ACT_OF}
    w = {}
    for pos, i in enumerate([i for i in ings if i not in BASE][:12]):
        w[ACT_OF.get(i, i)] = max(w.get(ACT_OF.get(i, i), 0), 1.0 / (1 + pos * 0.25))
    for a in acts:
        w[a] = max(w.get(a, 0), 1.0)
    return acts, w

def score(wa, wb):
    keys = set(wa) | set(wb)
    num = sum(min(wa.get(k, 0), wb.get(k, 0)) for k in keys)
    den = sum(max(wa.get(k, 0), wb.get(k, 0)) for k in keys)
    return num / den if den else 0

def fetch(code):
    url = f"https://world.openbeautyfacts.org/api/v2/product/{code}?fields=quantity,ingredients_text_en,ingredients_text"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
        p = json.load(r).get("product") or {}
    return {"q": (p.get("quantity") or "").strip(), "i": clean(p.get("ingredients_text_en") or p.get("ingredients_text") or "")}

def main():
    data = json.load(open("data/products.json", encoding="utf-8"))
    photos = json.load(open("data/photos.json", encoding="utf-8")) if os.path.exists("data/photos.json") else {}
    det = json.load(open(DET, encoding="utf-8")) if os.path.exists(DET) else {}
    if os.environ.get("DUPES_SKIP_FETCH") != "1":
        todo = [(pid, re.search(r"/product/(\d+)", v.get("source", ""))) for pid, v in photos.items() if pid not in det]
        todo = [(pid, m.group(1)) for pid, m in todo if m][:MAX_FETCH]
        print(f"Fetching {len(todo)} ingredient lists from Open Beauty Facts")
        fails = 0
        for n, (pid, code) in enumerate(todo, 1):
            try:
                det[pid] = fetch(code)
            except Exception as ex:
                fails += 1; print("fetch failed:", pid, ex)
                if fails > 100:
                    print("Too many failures, stopping"); break
            time.sleep(0.65)  # ~90 a minute, under OBF's limit
            if n % 500 == 0:
                json.dump(det, open(DET, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
                print(f"  {n} done")
        json.dump(det, open(DET, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    prods = {p["id"]: p for p in data["products"]}
    keyed = {}
    for pid, d in det.items():
        p = prods.get(pid)
        if p and len(d.get("i") or []) >= 5:
            acts, w = key_set(d["i"])
            if len(w) >= 3:
                keyed[pid] = (p["cat"], sub_for(p), p["brand"].lower(), acts, w)
    groups = {}
    for pid, k in keyed.items():
        groups.setdefault((k[0], k[1]), []).append(pid)
    out = {}
    for pid, (cat, sub, brand, acts, w) in keyed.items():
        res = []
        for q in groups[(cat, sub)]:
            if q == pid:
                continue
            _, _, qb, qacts, qw = keyed[q]
            if qb == brand or not acts <= qacts:
                continue
            s = score(w, qw)
            if s >= 0.45:
                shared = sorted((set(w) & set(qw)), key=lambda k: (k not in ACTIVES, -w[k]))[:5]
                res.append({"id": q, "score": round(s, 2), "shared": shared})
        res.sort(key=lambda r: -r["score"])
        if res:
            out[pid] = res[:6]
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"Dupes: {len(det)} ingredient lists, {len(keyed)} usable, {len(out)} products with matches")

if __name__ == "__main__":
    main()
