"""Extra pages and features, added to dist/ after scripts/build_site.py (Emad's picks, 2026-12-13):

  A. "X vs Y" comparison pages (/compare/...), made from our own prices and ingredient lists
  1. Today's price drops (/price-drops.html), from data/price-history.json
  2. Price history chart on each product page
  3. "Find my routine" skincare quiz (/routine.html + /data/routine.json)
  4. Ingredient badges (fragrance-free, alcohol-free, key actives, may suit dry/oily/sensitive skin)
  5. Heart / saved list (static/extras.js, /saved.html), stored on the visitor's device, no login
  6. Seasonal pages: Valentine's gifts, gifts under $25, January sales

Kept in its own file so it doesn't clash with other work on build_site.py. Run after build_site.py:
    python scripts/build_extras.py
"""
import html, json, os, re, sys, urllib.parse
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_site as bs
from taxonomy import sub_for

e = html.escape
SITE = bs.SITE
TODAY = date.today()
EURO = ["DE", "FR", "ES", "IT", "NL", "IE", "EU"]

# ---------- data ----------
DATA = json.load(open("data/products.json", encoding="utf-8"))
PRODS = DATA["products"]
for p in PRODS:
    for rg in bs.PAUSED:
        (p.get("offers") or {}).pop(rg, None)
    p["sub"] = sub_for(p)
BY_ID = {p["id"]: p for p in PRODS}
HIST = json.load(open("data/price-history.json", encoding="utf-8")) if os.path.exists("data/price-history.json") else {}
DET = json.load(open("data/obf-details.json", encoding="utf-8")) if os.path.exists("data/obf-details.json") else {}
DUPES = json.load(open("data/dupes.json", encoding="utf-8")) if os.path.exists("data/dupes.json") else {}
PHOTOS = json.load(open("data/photos.json", encoding="utf-8")) if os.path.exists("data/photos.json") else {}
for p in PRODS:  # same photo rule as build_site.py
    if not p.get("image") and p["id"] in PHOTOS:
        p["image"] = PHOTOS[p["id"]]["image"]
RANK = lambda p: (p.get("rank") or 9999, p["name"])

def priced(p, rg):
    return sorted((o for o in (p.get("offers") or {}).get(rg, []) if o.get("price") is not None), key=lambda o: o["price"])

def low(p, rg):
    pr = priced(p, rg)
    return (pr[0]["price"], pr[0]["source"]) if pr else None

def price_map(p):
    """{region: [price, store]} for every region with a price."""
    return {rg: [round(lp[0], 2), lp[1]] for rg in bs.REGIONS if (lp := low(p, rg))}

def any_price(p):
    return bool(price_map(p))

# ---------- 4. ingredient badges ----------
def has(ings, *words):
    return any(any(w in i for w in words) for i in ings)

ACT_NAMES = {}
try:
    import dupes as _d
    ACT_OF = _d.ACT_OF
except Exception:
    ACT_OF = {}
SHOW_ACTIVES = ["retinol", "retinal", "retinyl", "vitamin c", "niacinamide", "hyaluronic acid", "salicylic acid", "glycolic acid",
                "azelaic acid", "benzoyl peroxide", "ceramides", "peptides", "centella", "snail mucin", "tranexamic acid", "alpha arbutin",
                "bakuchiol", "squalane", "panthenol", "urea", "zinc oxide", "caffeine", "argan oil", "shea butter", "biotin", "rosemary oil",
                "ketoconazole", "pyrithione zinc", "minoxidil", "zinc pca", "mandelic acid"]

def ingredients(p):
    return (DET.get(p["id"]) or {}).get("i") or []

def actives(p):
    ings = ingredients(p)
    found = {ACT_OF[i] for i in ings if i in ACT_OF}
    return [a for a in SHOW_ACTIVES if a in found]

def badges(p):
    """Labels worked out from the published ingredient list. Returns (free_of, actives, suits)."""
    ings = ingredients(p)
    if len(ings) < 4 or p["cat"] in ("frag", "acc"):
        return [], [], []
    free = []
    if not has(ings, "fragrance", "parfum", "perfume", "aroma"):
        free.append("Fragrance-free")
    if not any(i in ("alcohol", "alcohol denat", "alcohol denat.", "ethanol", "sd alcohol 40-b", "denatured alcohol") for i in ings):
        free.append("Alcohol-free")
    if not has(ings, "paraben"):
        free.append("Paraben-free")
    if (p.get("sub") in ("Cleansers", "Shampoo", "Body wash & soap", "Conditioner")) and not has(ings, "lauryl sulfate", "laureth sulfate"):
        free.append("Sulfate-free")
    if p["cat"] in ("hair", "skin") and not has(ings, "dimethicone", "siloxane", "methicone"):
        free.append("Silicone-free")
    acts = actives(p)
    suits = []
    if p["cat"] == "skin":
        A = set(acts)
        if A & {"ceramides", "hyaluronic acid", "squalane", "shea butter", "urea"}:
            suits.append("dry skin")
        if A & {"salicylic acid", "niacinamide", "zinc pca", "benzoyl peroxide", "azelaic acid"}:
            suits.append("oily and acne-prone skin")
        if "Fragrance-free" in free and "Alcohol-free" in free and (A & {"centella", "panthenol", "ceramides"} or has(ings, "allantoin", "avena sativa", "colloidal oat")):
            suits.append("sensitive skin")
    return free, acts, suits

def badges_html(p):
    free, acts, suits = badges(p)
    if not (free or acts or suits):
        return ""
    chips = "".join(f'<span class="xb ok">✓ {e(b)}</span>' for b in free)
    chips += "".join(f'<span class="xb act">With {e(a)}</span>' for a in acts[:5])
    chips += "".join(f'<span class="xb suit">May suit {e(s)}</span>' for s in suits)
    return (f'<div class="xbadges" aria-label="From the ingredient list">{chips}</div>'
            '<p class="xnote">Worked out from the published ingredient list. Always patch-test, and check the label if you have allergies.</p>')

# ---------- 2. price history ----------
def series(pid, rg):
    """Daily lowest price across stores for one region: [(date, price)]."""
    day = {}
    for key, v in (HIST.get(pid) or {}).items():
        r, _ = key.split("|", 1)
        if r != rg:
            continue
        for d, pr in v.get("h") or []:
            if pr is not None:
                day[d] = min(day.get(d, pr), pr)
    return sorted(day.items())

def chart_svg(pts, rg):
    W, H, L, R, T, B = 560, 150, 72, 16, 14, 28
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or max(hi * 0.1, 1)
    d0 = date.fromisoformat(pts[0][0]); d1 = date.fromisoformat(pts[-1][0]); days = max((d1 - d0).days, 1)
    X = lambda d: L + (date.fromisoformat(d) - d0).days / days * (W - L - R)
    Y = lambda v: H - B - (v - lo) / span * (H - T - B) if hi != lo else (H - B + T) / 2
    xy = [(X(d), Y(v)) for d, v in pts]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3"/>' for x, y in xy)
    m = bs.money
    ylab = (f'<text x="{L - 8}" y="{Y(hi) + 4:.1f}" text-anchor="end">{e(m(hi, rg))}</text>'
            + (f'<text x="{L - 8}" y="{Y(lo) + 4:.1f}" text-anchor="end">{e(m(lo, rg))}</text>' if hi != lo else ""))
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Lowest price over time" class="xchart">'
            f'<line x1="{L}" y1="{H - B}" x2="{W - R}" y2="{H - B}" class="ax"/>'
            f'<polyline points="{line}" fill="none"/>{dots}{ylab}'
            f'<text x="{L}" y="{H - 8}">{e(pts[0][0])}</text><text x="{W - R}" y="{H - 8}" text-anchor="end">{e(pts[-1][0])}</text></svg>')

def history_html(p):
    out = []
    for rg in bs.REGIONS:
        pts = series(p["id"], rg)
        if len(pts) < 2:
            continue
        vals = [v for _, v in pts]
        lo = min(vals); lo_d = [d for d, v in pts if v == lo][-1]
        now = vals[-1]
        if now <= lo:
            verdict = "Today's price is the lowest we have seen."
        else:
            verdict = f"Today it is {round((now / lo - 1) * 100)}% above the lowest we have seen."
        out.append(f'<section class="card xhist" data-hregion="{rg}"><h2>Price history</h2>'
                   f'<p class="sub" style="font-size:15px;margin:0">Lowest price in {e(bs.REGIONS[rg][0])} since we started tracking on {e(pts[0][0])}: '
                   f'<strong style="color:var(--best)">{e(bs.money(lo, rg))}</strong> on {e(lo_d)}. {verdict}</p>{chart_svg(pts, rg)}</section>')
    return "".join(out)

def drop_of(pid, rg):
    """(drop %, now, before) when the latest lowest price is 5%+ under the highest of the 30 days before it."""
    pts = series(pid, rg)
    if len(pts) < 2:
        return None
    last_d, now = pts[-1]
    if date.fromisoformat(last_d) < TODAY - timedelta(days=4):
        return None
    cut = (date.fromisoformat(last_d) - timedelta(days=30)).isoformat()
    before = [v for d, v in pts[:-1] if d >= cut]
    if not before:
        return None
    was = max(before)
    pct = round((1 - now / was) * 100)
    return (pct, now, was) if pct >= 5 else None

# ---------- page shell ----------
TPL = open("src/index.html", encoding="utf-8").read()
STYLE = re.search(r"<style>.*?</style>", TPL, re.S).group(0)
FONTS = re.search(r'<link rel="stylesheet"[^>]+>', TPL).group(0)

def page(path, title, desc, body, ld=None, wide=False):
    lds = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>\n' for x in (ld or []))
    out = (bs.head(title, desc, path, FONTS + "\n" + STYLE + "\n" + lds)
           + f'''</head>
<body>
{bs.TOPBAR}
<header><div class="wrap"><a class="logo display" href="/"><i aria-hidden="true"></i>Butyfy</a>{bs.nav("en", "/", ["en"])}</div></header>
<main class="wrap block" style="padding-top:28px;max-width:{1100 if wide else 860}px">
{body}
{bs.ad("bottom")}
</main>
<footer><div class="wrap">{bs.FOOTNAV}<span>We help you find your products at the best price across all platforms.</span><span>© 2026 Butyfy · butyfy.com</span></div></footer>
</body>
</html>
''')
    fp = "dist" + path
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    with open(fp, "w", encoding="utf-8") as f:
        f.write(out)
    NEW_URLS.append(SITE + path)

NEW_URLS = []

def tile(p, extra="", only=None):
    """Small product card. Shows the US price; static/extras.js switches it to the visitor's region."""
    pm = price_map(p)
    first = pm.get("US") or (next(iter(pm.values())) if pm else None)
    frg = "US" if "US" in pm else (next(iter(pm)) if pm else "US")
    price = (f'<span class="bp"><strong>{e(bs.money(first[0], frg))}</strong> at {e(first[1])}</span>' if first
             else '<span class="bp"><span style="color:var(--muted)">See prices</span></span>')
    pic = (f'<img src="{e(p["image"])}" alt="" loading="lazy">' if p.get("image") else f'<span class="ini">{e(p["brand"][:1].upper())}</span>')
    return (f'<a class="xtile" href="/p/{e(p["id"])}.html" data-id="{e(p["id"])}" data-pr="{e(json.dumps(pm, separators=(",", ":")))}"'
            + (f' data-only="{only}"' if only else "") + f'><span class="xpic">{pic}</span>'
            f'<span class="xbrand">{e(p["brand"])}</span><span class="xname">{e(bs.sizes(p["name"]))}</span>{extra}{price}</a>')

def grid(items):
    return f'<div class="xgrid">{"".join(items)}</div>'

def one_per_brand(items, n):
    seen, out = set(), []
    for p in items:
        if p["brand"].lower() in seen:
            continue
        seen.add(p["brand"].lower()); out.append(p)
        if len(out) >= n:
            break
    return out

# ---------- 1. price drops ----------
def build_price_drops():
    drops = []
    for pid in HIST:
        p = BY_ID.get(pid)
        if not p:
            continue
        for rg in bs.REGIONS:
            d = drop_of(pid, rg)
            if d:
                drops.append((rg, d[0], p, d))
    drops.sort(key=lambda x: (-x[1], RANK(x[2])))
    tiles = []
    per = {}
    drops = spread(drops, key=lambda x: x[2]["brand"])
    for rg, pct, p, (_, now, was) in drops:
        if per.get(rg, 0) >= 60:
            continue
        per[rg] = per.get(rg, 0) + 1
        tiles.append(tile(p, f'<span class="flag">↓ {pct}% · was {e(bs.money(was, rg))}</span>', only=rg))
    fallback = one_per_brand(sorted((p for p in PRODS if any_price(p)), key=RANK), 24)
    body = (f'<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Today&rsquo;s beauty price drops</h1>'
            '<p class="sub">Products that just got cheaper, compared with their price over the last 30 days. We check prices every two days, '
            'so this list changes often. Prices are for your country.</p>'
            + (grid(tiles) if tiles else "")
            + f'<div class="xempty" {"hidden" if tiles else ""}><p class="sub" style="margin-top:20px">No big drops in your country right now. '
              'We are tracking new prices every two days, so check back soon. Meanwhile, popular products at today&rsquo;s best price:</p>'
            + grid(tile(p) for p in fallback) + '</div>'
            + '<p class="sub" style="margin-top:24px;font-size:14px">Want to keep an eye on a product? Tap the heart on it to save it, '
              'then see your <a href="/saved.html">saved list</a> any time.</p>')
    page("/price-drops.html", "Today's beauty price drops: skincare, makeup & fragrance deals | Butyfy",
         "Beauty products that just dropped in price across Amazon, eBay, Walmart, Boots, Lookfantastic and more. Updated every two days.", body,
         ld=[crumbs("Price drops", "/price-drops.html")], wide=True)
    return len(drops)

def crumbs(name, path):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Butyfy", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": name, "item": SITE + path}]}

# ---------- A. X vs Y comparison pages ----------
ASCII = re.compile(r"^[\x20-\x7E’]+$")
import csv as _csv
COUNTRY = {r["id"]: r.get("country") or "" for r in _csv.DictReader(open("data/top-us-products.csv", encoding="utf-8"))} if os.path.exists("data/top-us-products.csv") else {}
def english(p):
    """Skip imported product names in other languages/scripts on English-only pages (quiz, comparisons)."""
    return COUNTRY.get(p["id"], "US") in ("US", "CA", "UK") and bool(ASCII.match(p["brand"] + p["name"])) and not re.search(r"\b(und|mit|f\u00fcr|pour|avec|tegen|voor|creme|cr\u00e8me|lsf|gezicht|huid|haut|visage|piel|para|con)\b", p["name"], re.I)

def spread(items, key=lambda x: x["brand"]):
    """Emad's rule: never two products of the same brand close together (3 other brands in between when possible)."""
    out, rest = [], list(items)
    while rest:
        recent = {key(x).lower() for x in out[-3:]}
        i = next((k for k, x in enumerate(rest) if key(x).lower() not in recent), 0)
        out.append(rest.pop(i))
    return out

def pair_ok(a, b):
    import difflib
    ka, kb = (re.sub(r"[^a-z]", "", x["brand"].lower()) for x in (a, b))
    if ka[:5] == kb[:5] or difflib.SequenceMatcher(None, ka, kb).ratio() > 0.75:
        return False  # same brand spelled two ways (Dr Bronner's / Dr Bonner's)
    if a["sub"] in ("Accessories", "Other") or b["sub"] in ("Accessories", "Other") or a["cat"] != b["cat"]:
        return False
    if difflib.SequenceMatcher(None, a["name"].lower(), b["name"].lower()).ratio() > 0.85:
        return False  # same product sold under a maker's name (Sensodyne / GSK)
    return english(a) and english(b) and ((ingredients(a) and ingredients(b)) or (any_price(a) and any_price(b)))

def pick_pairs(limit=int(os.environ.get("COMPARE_MAX", "800"))):
    pairs, seen = [], set()
    def add(a, b):
        k = tuple(sorted((a["id"], b["id"])))
        if k in seen or not pair_ok(a, b):
            return
        seen.add(k); pairs.append((a, b) if RANK(a) <= RANK(b) else (b, a))
    # 1) best sellers against the next best sellers of the same type (what people search: "CeraVe vs Cetaphil")
    by_type = {}
    for p in sorted(PRODS, key=RANK):
        if p["cat"] != "acc":
            by_type.setdefault((p["cat"], p["sub"]), []).append(p)
    for lst in by_type.values():
        top = one_per_brand(lst, 10)
        for i, a in enumerate(top):
            for b in top[i + 1:i + 3]:
                add(a, b)
    # 2) dupes: products with similar key ingredients
    for pid, ds in sorted(DUPES.items(), key=lambda kv: RANK(BY_ID[kv[0]]) if kv[0] in BY_ID else (9999, "")):
        a = BY_ID.get(pid)
        for d in ds[:2]:
            b = BY_ID.get(d["id"])
            if a and b:
                add(a, b)
    pairs.sort(key=lambda ab: RANK(ab[0])[0] + RANK(ab[1])[0])
    pairs = pairs[:limit]
    # 3) Emad 2026-12-15: every Celixi product against the best sellers of the same type (other brands), always built.
    for a in FEATURED:
        same = [b for b in sorted(PRODS, key=RANK) if b["cat"] == a["cat"] and b["sub"] == a["sub"] and b["brand"] != bs.FEATURED_BRAND and pair_ok(a, b)]
        for b in one_per_brand(same, 6):
            k = tuple(sorted((a["id"], b["id"])))
            if k not in seen and pair_ok(a, b):
                seen.add(k); pairs.append((b, a))
    return pairs

FEATURED = [p for p in sorted(PRODS, key=RANK) if p["brand"] == bs.FEATURED_BRAND]

def featured_box(a, b):
    """Labelled Celixi pick of the same type on comparison pages that don't already include Celixi."""
    if bs.FEATURED_BRAND in (a["brand"], b["brand"]):
        return ""
    pick = ([q for q in FEATURED if q["cat"] == a["cat"] and q["sub"] == a["sub"]] or [q for q in FEATURED if q["cat"] == a["cat"]])[:2]
    if not pick:
        return ""
    tag = '<span class="spon" style="font-size:10px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:2px 7px;border-radius:6px;background:var(--tint);color:var(--accent)">Featured</span>'
    links = " · ".join(f'<a href="/compare/{cmp_slug(b2, q)}.html">{e(short(b2))} vs {e(short(q))}</a>' for q in pick for b2 in (a, b) if (b2["id"], q["id"]) in CMP_SET)
    return (f'<h2 class="display" style="font-size:22px">{tag} Also compare: {e(bs.FEATURED_BRAND)}</h2>'
            f'<p class="sub" style="font-size:14px">A featured brand with a similar product. Check its price and ingredients too.</p>'
            + grid([tile(q) for q in pick]) + (f'<p class="sub" style="font-size:14px">{links}</p>' if links else ""))

CMP_SET = set()

def short(p):
    return f'{p["brand"]} {bs.sizes(p["name"])}'

def per_oz(p, rg="US"):
    lp = low(p, rg)
    if not lp or not p.get("size") or not p["size"].get("v"):
        return None
    oz = p["size"]["v"] / (28.3495 if p["size"]["u"] == "g" else 29.5735)
    return lp[0] / oz

def cmp_slug(a, b):
    return f'{a["id"]}-vs-{b["id"]}'[:180]

def build_compare():
    pairs = pick_pairs()
    CMP_SET.update((x["id"], y["id"]) for x, y in pairs)
    hub = {}
    for a, b in pairs:
        slug = cmp_slug(a, b)
        A, B = short(a), short(b)
        rows = []
        def row(label, va, vb):
            rows.append(f'<tr><th scope="row">{label}</th><td>{va}</td><td>{vb}</td></tr>')
        row("Brand", e(a["brand"]), e(b["brand"]))
        row("Type", e(f'{bs.CATS.get(a["cat"], "")} · {a["sub"]}'), e(f'{bs.CATS.get(b["cat"], "")} · {b["sub"]}'))
        for rg in ["US", "UK", "CA", "DE", "FR"]:
            la, lb = low(a, rg), low(b, rg)
            if la or lb:
                fm = lambda x: f'{e(bs.money(x[0], rg))} <small>at {e(x[1])}</small>' if x else '<small>See stores</small>'
                row(f"Lowest price ({rg})", fm(la), fm(lb))
        ua, ub = per_oz(a), per_oz(b)
        if ua and ub:
            row("Price per oz (US)", e(bs.money(ua, "US")), e(bs.money(ub, "US")))
        aa, ab_ = actives(a), actives(b)
        if aa or ab_:
            row("Key ingredients", e(", ".join(aa) or "—"), e(", ".join(ab_) or "—"))
        fa, fb = badges(a)[0], badges(b)[0]
        if fa or fb:
            row("Free of", e(", ".join(x.replace("-free", "") for x in fa) or "—"), e(", ".join(x.replace("-free", "") for x in fb) or "—"))
        sa, sb = badges(a)[2], badges(b)[2]
        if sa or sb:
            row("May suit", e(", ".join(sa) or "—"), e(", ".join(sb) or "—"))
        ia, ib = set(ingredients(a)), set(ingredients(b))
        shared = [i for i in ingredients(a) if i in ib and i not in ("water",)][:8]
        # verdict lines and FAQ answers
        faq, verdict = [], []
        la, lb = low(a, "US"), low(b, "US")
        if la and lb:
            ch, ex = (a, b) if la[0] <= lb[0] else (b, a)
            lc, le = (la, lb) if ch is a else (lb, la)
            t = (f'In the US, {short(ch)} is cheaper right now: {bs.money(lc[0], "US")} at {lc[1]}, against {bs.money(le[0], "US")} for {short(ex)}.'
                 if lc[0] < le[0] else f'In the US, both cost about the same right now ({bs.money(lc[0], "US")}).')
            if ua and ub and (ua < ub) != (la[0] < lb[0]):
                t += f' Per ounce, though, {short(a if ua < ub else b)} is better value.'
            verdict.append(t); faq.append((f"Which is cheaper, {A} or {B}?", t))
        else:
            t = f"Prices change often. Open each product to see today's price at every store in your country."
            faq.append((f"Which is cheaper, {A} or {B}?", t))
        if ia and ib:
            if shared:
                t = (f'They share {len(ia & ib)} ingredients, including {", ".join(shared[:5])}. '
                     + (f'Only {A} has {", ".join(x for x in aa if x not in ab_)}. ' if [x for x in aa if x not in ab_] else "")
                     + (f'Only {B} has {", ".join(x for x in ab_ if x not in aa)}. ' if [x for x in ab_ if x not in aa] else "")
                     + "The same ingredients don't always mean the same amounts or results.")
            else:
                t = "Their ingredient lists are quite different, so they may feel and work differently."
            verdict.append(t); faq.append((f"Do {A} and {B} have the same ingredients?", t))
        if sa or sb:
            t = "; ".join(f'{short(x)} may suit {", ".join(s)}' for x, s in ((a, sa), (b, sb)) if s) + ", based on its ingredient list."
            faq.append(("Which one is better for my skin type?", t[0].upper() + t[1:]))
        pic = lambda p: (f'<img src="{e(p["image"])}" alt="{e(short(p))}" loading="lazy">' if p.get("image") else f'<span class="ini">{e(p["brand"][:1].upper())}</span>')
        heads = "".join(f'<a class="xvs-p" href="/p/{e(p["id"])}.html"><span class="xpic">{pic(p)}</span><strong>{e(short(p))}</strong><span class="xlink">See all prices →</span></a>' for p in (a, b))
        faq_html = "".join(f'<details><summary>{e(q)}</summary><p>{e(t)}</p></details>' for q, t in faq)
        body = (f'<p class="brand"><a href="/" style="color:inherit">Home</a> › <a href="/compare/" style="color:inherit">Compare</a></p>'
                f'<h1 class="display" style="font-size:clamp(26px,3.6vw,40px)">{e(A)} vs {e(B)}</h1>'
                f'<p class="sub">Price, value and ingredients side by side. Prices come from the stores we track and can change.</p>'
                f'<div class="xvs">{heads}<span class="xvs-mid" aria-hidden="true">vs</span></div>'
                + "".join(f'<p class="advice">{e(v)}</p>' for v in verdict)
                + f'<div style="overflow-x:auto"><table class="xtable"><thead><tr><th></th><th>{e(A)}</th><th>{e(B)}</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
                + (f'<p class="sub" style="font-size:14px">Shared ingredients: {e(", ".join(shared))}.</p>' if shared else "")
                + featured_box(a, b)
                + f'<h2 class="display" style="font-size:22px">Questions</h2><div class="faq">{faq_html}</div>')
        ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                  {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": t}} for q, t in faq]},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "Butyfy", "item": SITE + "/"},
                  {"@type": "ListItem", "position": 2, "name": "Compare", "item": SITE + "/compare/"},
                  {"@type": "ListItem", "position": 3, "name": f"{A} vs {B}"}]}]
        desc = f"{A} vs {B}: compare today's prices, price per ounce and key ingredients side by side."
        title = f"{A} vs {B}: price & ingredients | Butyfy"
        page(f"/compare/{slug}.html", title if len(title) <= 75 else f"{A} vs {B} | Butyfy", desc, body, ld=ld)
        hub.setdefault(bs.CATS.get(a["cat"], "Beauty"), []).append((slug, A, B))
    links = "".join(f'<h2>{e(c)}</h2><ul class="xlist">' + "".join(f'<li><a href="/compare/{s}.html">{e(x)} vs {e(y)}</a></li>' for s, x, y in v) + "</ul>"
                    for c, v in sorted(hub.items(), key=lambda kv: list(bs.CATS.values()).index(kv[0]) if kv[0] in bs.CATS.values() else 9))
    page("/compare/index.html", "Compare beauty products side by side: price & ingredients | Butyfy",
         "Head-to-head comparisons of popular skincare, makeup, hair and fragrance products: today's prices, value per ounce and key ingredients.",
         '<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Compare products side by side</h1>'
         '<p class="sub">Popular products head to head: today&rsquo;s prices, value per ounce and key ingredients.</p>' + links,
         ld=[crumbs("Compare", "/compare/")], wide=True)
    NEW_URLS[-1] = SITE + "/compare/"
    return pairs

# ---------- 3. routine quiz ----------
STEPS = [("cleanser", "Cleanser", "Cleansers"), ("serum", "Serum", "Serums & treatments"), ("moisturizer", "Moisturizer", "Moisturizers"), ("sunscreen", "Sunscreen", "Sunscreen")]

def build_routine():
    out = {}
    for key, label, sub in STEPS:
        cands = [p for p in sorted(PRODS, key=RANK) if p["cat"] == "skin" and p["sub"] == sub and english(p) and (ingredients(p) or any_price(p))]
        lst = []
        for p in cands[:150]:
            free, acts, suits = badges(p)
            lst.append({"id": p["id"], "b": p["brand"], "n": bs.sizes(p["name"]), "img": p.get("image") or "", "r": p.get("rank") or 9999,
                        "a": acts, "s": suits, "f": "Fragrance-free" in free, "k": bool(ingredients(p)), "pr": price_map(p)})
        out[key] = {"label": label, "items": lst}
    with open("dist/data/routine.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    body = '''<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Find my skincare routine</h1>
<p class="sub">Answer 3 quick questions. We pick a cleanser, serum, moisturizer and sunscreen that fit your skin and budget, at the best price we can find in your country.</p>
<form id="quiz" class="xquiz">
<fieldset><legend>1. What is your skin like?</legend>
<label><input type="radio" name="type" value="dry" required> Dry or tight</label><label><input type="radio" name="type" value="oily"> Oily or shiny</label>
<label><input type="radio" name="type" value="combo"> Combination</label><label><input type="radio" name="type" value="normal"> Normal</label>
<label><input type="radio" name="type" value="sensitive"> Sensitive or easily red</label></fieldset>
<fieldset><legend>2. What would you most like to improve?</legend>
<label><input type="radio" name="goal" value="acne" required> Breakouts and blemishes</label><label><input type="radio" name="goal" value="spots"> Dark spots and uneven tone</label>
<label><input type="radio" name="goal" value="lines"> Fine lines</label><label><input type="radio" name="goal" value="redness"> Redness and irritation</label>
<label><input type="radio" name="goal" value="dull"> Dull, tired skin</label><label><input type="radio" name="goal" value="hydrate"> Just keep it healthy and hydrated</label></fieldset>
<fieldset><legend>3. Budget per product</legend>
<label><input type="radio" name="budget" value="15" required> Under $15 / £15 / €15</label><label><input type="radio" name="budget" value="30"> Under 30</label>
<label><input type="radio" name="budget" value="0"> No limit</label></fieldset>
<button type="submit" class="xbtn">Show my routine</button>
</form>
<div id="routine" aria-live="polite"></div>
<p class="xnote" style="margin-top:20px">Picks are based on published ingredient lists and today&rsquo;s prices, not medical advice. Patch-test new products, and see a dermatologist for skin problems.</p>
<script src="/routine.js" defer></script>'''
    page("/routine.html", "Find my skincare routine: free quiz with the best prices | Butyfy",
         "Answer 3 questions and get a cleanser, serum, moisturizer and sunscreen that suit your skin type, concern and budget, at the best price.", body,
         ld=[crumbs("Find my routine", "/routine.html")])

# ---------- 5. saved list ----------
def build_saved():
    body = ('<h1 class="display" style="font-size:clamp(28px,4vw,44px)">My saved products</h1>'
            '<p class="sub">Tap the ♡ on any product to save it here. Your list stays on this device; no account needed.</p>'
            '<div id="saved" class="xgrid" style="margin-top:16px"></div>'
            '<p id="saved-empty" class="sub" hidden>Nothing saved yet. Browse <a href="/price-drops.html">today&rsquo;s price drops</a> or <a href="/">best sellers</a> and tap ♡ to save.</p>')
    page("/saved.html", "My saved products | Butyfy", "Your saved beauty products and their best prices today.", body)
    NEW_URLS.pop()  # personal page: not in the sitemap
    with open("dist/saved.html", encoding="utf-8") as f:
        h = f.read()
    with open("dist/saved.html", "w", encoding="utf-8") as f:
        f.write(h.replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1))

# ---------- 6. seasonal pages ----------
def under(p, cap):
    return any(v[0] <= cap for rg, v in price_map(p).items())

def build_seasonal():
    pop = sorted(PRODS, key=RANK)
    women = one_per_brand([p for p in pop if p["cat"] == "frag" and p["sub"] in ("Women", "Unisex")], 12)
    men = one_per_brand([p for p in pop if p["cat"] == "frag" and p["sub"] == "Men"], 8)
    lips = one_per_brand([p for p in pop if (p["cat"] == "makeup" and p["sub"] == "Lips") or (p["sub"] == "Lip care")], 8)
    sets = one_per_brand([p for p in pop if "gifts" in bs.collections_for(p)], 12)
    small = one_per_brand([p for p in pop if under(p, 25) and p["cat"] in ("skin", "makeup", "body", "frag", "hair")], 16)
    vday = date(TODAY.year if TODAY <= date(TODAY.year, 2, 14) else TODAY.year + 1, 2, 14)
    sec = lambda t, s, items: (f'<h2 class="display" style="font-size:24px;margin-top:28px">{t}</h2><p class="sub" style="font-size:15px">{s}</p>' + grid(tile(p) for p in items)) if items else ""
    page("/valentines-day-beauty-gifts.html", f"Valentine's Day beauty gifts {vday.year}: perfume, lipstick & sets at the best price | Butyfy",
         "Valentine's Day beauty gift ideas for her and for him: best-selling perfumes, lipsticks and gift sets, with the cheapest store for each.",
         f'<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Valentine&rsquo;s Day beauty gifts</h1>'
         f'<p class="sub">Valentine&rsquo;s Day is {vday.strftime("%A, %B")} {vday.day}. Order a week ahead to be safe with shipping. '
         'Every pick below links to the cheapest store we found in your country.</p>'
         + sec("Perfume for her", "The best-selling fragrances people actually reach for.", women)
         + sec("Fragrance for him", "Popular men&rsquo;s scents.", men)
         + sec("Lipsticks and lip treats", "A small, easy win.", lips)
         + sec("Gift sets", "Ready-made sets: often better value than buying each item.", sets)
         + sec("Under $25", "Thoughtful gifts that don&rsquo;t break the bank.", small[:8]),
         ld=[crumbs("Valentine's Day beauty gifts", "/valentines-day-beauty-gifts.html")], wide=True)
    page("/gifts-under-25.html", "Beauty gifts under $25 / £25 / €25 at the best price | Butyfy",
         "Beauty gifts under 25: best-selling skincare, makeup, fragrance and sets, each with the cheapest store we found.",
         '<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Beauty gifts under 25</h1>'
         '<p class="sub">Best sellers under $25, £25 or €25 today, with the cheapest store for each. Prices change, so the list updates every two days.</p>'
         f'<div data-max="25">{grid(tile(p) for p in small)}</div>'
         + sec("Gift sets", "Sets and kits people love to get.", sets[:8]),
         ld=[crumbs("Gifts under 25", "/gifts-under-25.html")], wide=True)
    deals = []
    for pid in HIST:
        p = BY_ID.get(pid)
        if p and any(drop_of(pid, rg) for rg in bs.REGIONS):
            deals.append(p)
    deals = one_per_brand(sorted(deals, key=RANK), 16)
    best = {c: one_per_brand([p for p in pop if p["cat"] == c and any_price(p)], 8) for c in ("skin", "makeup", "hair", "frag", "body")}
    page("/january-sales-beauty-deals.html", f"January sales {TODAY.year + (1 if TODAY.month == 12 else 0)}: best beauty deals right now | Butyfy",
         "The best beauty deals in the January sales: skincare, makeup, hair and fragrance price drops across Amazon, eBay, Boots, Lookfantastic and more.",
         '<h1 class="display" style="font-size:clamp(28px,4vw,44px)">January sales: beauty deals</h1>'
         '<p class="sub">Stores cut prices after the holidays, but not every &ldquo;sale&rdquo; is a real deal. We compare each price with its own history, '
         'so you can see what really got cheaper. Updated every two days.</p>'
         + sec("Real price drops", "Cheaper now than in the last 30 days.", deals)
         + "".join(sec(f"Best-selling {bs.CATS[c].lower()} at today&rsquo;s best price", "", v) for c, v in best.items())
         + '<p class="sub" style="margin-top:24px">See every drop on <a href="/price-drops.html">today&rsquo;s price drops</a>.</p>',
         ld=[crumbs("January sales beauty deals", "/january-sales-beauty-deals.html")], wide=True)

# ---------- 2 + 4 + 5 on product pages, links on every page ----------
def close_div(h, start):
    """Index just after the </div> that closes the <div ...> starting at `start`."""
    depth, i = 0, start
    for m in re.finditer(r"<div\b|</div>", h[start:]):
        depth += 1 if m.group(0) == "<div" else -1
        if depth == 0:
            return start + m.end()
    return -1

def heart(pid):
    return f'<button type="button" class="xheart" data-id="{e(pid)}" aria-pressed="false" aria-label="Save this product">♡ <span>Save</span></button>'

def enhance_products():
    n = 0
    for p in PRODS:
        fp = f'dist/p/{p["id"]}.html'
        if not os.path.exists(fp):
            continue
        h = open(fp, encoding="utf-8").read()
        h1 = h.find("</h1>")
        if h1 > 0:
            h = h[:h1 + 5] + f'\n<div class="xrow">{heart(p["id"])}</div>\n{badges_html(p)}' + h[h1 + 5:]
        hist = history_html(p)
        rs = h.find('<div id="regions"')
        if hist and rs > 0:
            end = close_div(h, rs)
            if end > 0:
                h = h[:end] + f'\n<div id="xhistory" style="display:grid;gap:16px;margin-top:16px">{hist}</div>' + h[end:]
                n += 1
        open(fp, "w", encoding="utf-8").write(h)
    return n

STRIP = {"en": [("/price-drops.html", "Today’s price drops"), ("/routine.html", "Find my routine"), ("/compare/", "Compare products"),
                ("/valentines-day-beauty-gifts.html", "Valentine’s gifts"), ("/gifts-under-25.html", "Gifts under 25"), ("/january-sales-beauty-deals.html", "January sales"), ("/saved.html", "♡ Saved")],
         "fr": ["Baisses de prix du jour", "Ma routine idéale", "Comparer des produits", "Cadeaux Saint-Valentin", "Cadeaux à moins de 25 €", "Soldes de janvier", "♡ Mes favoris"],
         "es": ["Bajadas de precio de hoy", "Mi rutina ideal", "Comparar productos", "Regalos San Valentín", "Regalos por menos de 25 €", "Rebajas de enero", "♡ Guardados"],
         "de": ["Preissenkungen heute", "Meine Pflegeroutine", "Produkte vergleichen", "Valentinstag-Geschenke", "Geschenke unter 25 €", "Januar-Sale", "♡ Gemerkt"]}
NAVWORD = {"en": "Price drops", "fr": "Baisses de prix", "es": "Bajadas de precio", "de": "Preissenkungen"}

def links_everywhere():
    for root, _, files in os.walk("dist"):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            fp = os.path.join(root, fn)
            h = open(fp, encoding="utf-8").read()
            if 'http-equiv="refresh"' in h:
                continue
            lang = (re.search(r'<html lang="(\w+)"', h) or [None, "en"])[1]
            h = h.replace("</head>", '<link rel="stylesheet" href="/extras.css">\n</head>', 1)
            h = re.sub(r'(<nav aria-label="Main">)', r'\1<a href="/price-drops.html">' + NAVWORD.get(lang, NAVWORD["en"]) + "</a>", h, count=1)
            h = re.sub(r'(<nav aria-label="Footer">.*?)</nav>', lambda m: m.group(1) + '<a href="/price-drops.html">Price drops</a><a href="/compare/">Compare</a>'
                       '<a href="/routine.html">Routine quiz</a><a href="/saved.html">Saved</a></nav>', h, count=1, flags=re.S)
            if fn == "index.html" and '<div id="grid"' in h:
                labels = [t for _, t in STRIP["en"]] if lang not in STRIP or lang == "en" else STRIP[lang]
                strip = '<nav class="xstrip" aria-label="Shortcuts">' + "".join(f'<a href="{u}">{e(t)}</a>' for (u, _), t in zip(STRIP["en"], labels)) + "</nav>"
                h = h.replace('<div id="grid"', strip + '<div id="grid"', 1)
            h = h.replace("</body>", '<script src="/extras.js" defer></script>\n</body>', 1)
            open(fp, "w", encoding="utf-8").write(h)

def skimlinks(paths):
    if not bs.SKIMLINKS_JS:
        return
    for u in paths:
        fp = "dist" + u.replace(SITE, "")
        if fp.endswith("/"):
            fp += "index.html"
        if os.path.exists(fp):
            h = open(fp, encoding="utf-8").read()
            open(fp, "w", encoding="utf-8").write(h.replace("</body>", f'<script type="text/javascript" src="{bs.SKIMLINKS_JS}"></script>\n</body>', 1))

def sitemap():
    sm = open("dist/sitemap.xml", encoding="utf-8").read()
    add = "".join(f"<url><loc>{u}</loc><lastmod>{TODAY.isoformat()}</lastmod></url>\n" for u in NEW_URLS)
    open("dist/sitemap.xml", "w", encoding="utf-8").write(sm.replace("</urlset>", add + "</urlset>"))
    with open("dist/llms.txt", "a", encoding="utf-8") as f:
        f.write(f"\n## Tools\n\n- [Today's price drops]({SITE}/price-drops.html): beauty products that just got cheaper\n"
                f"- [Find my skincare routine]({SITE}/routine.html): 3-question quiz, picks by skin type and budget\n"
                f"- [Compare products]({SITE}/compare/): head-to-head price and ingredient comparisons\n"
                f"- [Valentine's Day beauty gifts]({SITE}/valentines-day-beauty-gifts.html)\n- [Beauty gifts under 25]({SITE}/gifts-under-25.html)\n"
                f"- [January sales beauty deals]({SITE}/january-sales-beauty-deals.html)\n")

def main():
    nd = build_price_drops()
    pairs = build_compare()
    build_routine()
    build_saved()
    build_seasonal()
    nh = enhance_products()
    skimlinks(list(NEW_URLS) + [SITE + "/saved.html"])
    links_everywhere()
    sitemap()
    print(f"Extras: {len(pairs)} comparison pages, {nd} price drops, {nh} price-history charts, "
          f"{sum(1 for p in PRODS if any(badges(p)))} products with ingredient badges, quiz, saved list, 3 seasonal pages")

if __name__ == "__main__":
    main()
