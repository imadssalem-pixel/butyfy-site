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
    # Emad 2026-12-16: on equal prices, stores that pay us go first
    return sorted((o for o in (p.get("offers") or {}).get(rg, []) if o.get("price") is not None), key=lambda o: (o["price"], not bs.earns(o)))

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
    # The history only holds the days a store's price CHANGED, so on each date every store counts with its
    # latest price until it was last seen. (Comparing only that day's changes made a newly added store look
    # like today's lowest price.)
    stores = [v for key, v in (HIST.get(pid) or {}).items() if key.split("|", 1)[0] == rg and v.get("h")]
    if not stores:
        return []
    seen = lambda v: v.get("s") or v["h"][-1][0]
    end = max(seen(v) for v in stores)
    out = []
    for d in sorted({c[0] for v in stores for c in v["h"]} | {end}):
        now = [p for p in ([c[1] for c in v["h"] if c[0] <= d][-1:] for v in stores if d <= seen(v)) if p and p[0] is not None]
        if now:
            out.append((d, min(p[0] for p in now)))
    # drop the added end date when nothing changed since the last change (no flat two-dot chart)
    if len(out) > 1 and out[-1][1] == out[-2][1] and not any(c[0] == end for v in stores for c in v["h"]):
        out.pop()
    return out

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

# ---------- 2b. price box at the top of product pages (Emad 2026-12-16, idealo style) ----------
SB_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SB_KEY = os.environ.get("SUPABASE_ANON_KEY", "").strip()
ALERTS_ON = bool(SB_URL and SB_KEY)  # price alerts switch on once the Supabase project exists (docs/price-alerts.md)
RANGES = [("3M", 90), ("6M", 182), ("1Y", 365)]
BAR = ["#0B7A3E", "#34B864", "#F4A6C6", "#E8669B", "#A81F5A"]  # same colours as the store price ranks

def alert_btn(pid, rg, price, big=False):
    if not ALERTS_ON:
        return ""
    return (f'<button type="button" class="xalert{" big" if big else ""}" data-id="{e(pid)}" data-rg="{rg}" data-price="{"" if price is None else price}">'
            f'<span aria-hidden="true">🔔</span> <span>{"Set a price alert" if price is not None else "Tell me when there is a price"}</span></button>')

def notify_btn(pid):
    return (f'<button type="button" class="xnotify" data-id="{e(pid)}" aria-pressed="false"><span aria-hidden="true">🔔</span> <span>Notify me</span></button>'
            if ALERTS_ON else "")

def price_bar(pts):
    """Where today's lowest price sits between the lowest and highest of the last 90 days (Emad's Low/Medium/High bar)."""
    if len(pts) < 2:
        return ""
    cut = (date.fromisoformat(pts[-1][0]) - timedelta(days=90)).isoformat()
    vals = [v for d, v in pts if d >= cut]
    lo, hi, now = min(vals), max(vals), vals[-1]
    if hi <= lo * 1.02:
        return ""
    pos = max(0.0, min(1.0, (now - lo) / (hi - lo)))
    word, note = (("Low", "a low price") if pos < 0.34 else ("Usual", "a usual price") if pos < 0.67 else ("High", "a high price"))
    segs = "".join(f'<i style="background:{c}"></i>' for c in BAR)
    return (f'<div class="xbar" role="img" aria-label="Price today: {word.lower()} compared with the last 90 days">'
            f'<p><strong>Price today: {word}</strong> <span>{note} compared with the last 90 days</span></p>'
            f'<div class="xbar-track">{segs}<b style="left:{pos * 100:.0f}%"></b></div>'
            '<div class="xbar-lbl"><span>Low</span><span>Usual</span><span>High</span></div></div>')

def history_block(pid, rg, pts):
    if len(pts) < 2:
        return ""
    last = date.fromisoformat(pts[-1][0])
    tabs, svgs = [], []
    for i, (lab, days) in enumerate(RANGES):
        cut = (last - timedelta(days=days)).isoformat()
        sel = [x for x in pts if x[0] >= cut]
        if len(sel) < 2:
            sel = pts[-2:]
        tabs.append(f'<button type="button" data-r="{lab}" aria-pressed="{"true" if i == 0 else "false"}">{lab}</button>')
        svgs.append(f'<div data-rv="{lab}"{"" if i == 0 else " hidden"}>{chart_svg(sel, rg)}</div>')
    vals = [v for _, v in pts]
    lo = min(vals); lo_d = [d for d, v in pts if v == lo][-1]
    verdict = ("Today's price is the lowest we have seen." if vals[-1] <= lo
               else f"Today it is {round((vals[-1] / lo - 1) * 100)}% above the lowest we have seen.")
    return (f'<div class="xhist"><div class="xhist-h"><h2>Price history</h2><div class="xtabs" role="group" aria-label="Time range">{"".join(tabs)}</div></div>'
            f'{"".join(svgs)}<p class="sub" style="font-size:13px;margin:0">Lowest since we started tracking on {e(pts[0][0])}: '
            f'<strong style="color:var(--best)">{e(bs.money(lo, rg))}</strong> on {e(lo_d)}. {verdict}</p></div>')

def top_html(p):
    out = []
    for rg in bs.REGIONS:
        offs = (p.get("offers") or {}).get(rg) or []
        if not offs:
            continue
        pr = priced(p, rg)
        pts = series(p["id"], rg)
        body = ""
        if pr:
            body += price_bar(pts)
        body += alert_btn(p["id"], rg, pr[0]["price"] if pr else None, big=True)
        if ALERTS_ON:
            body += '<p class="xnote">Free. We email you when the price drops. Stop anytime.</p>'
        body += history_block(p["id"], rg, pts)
        if body:  # the lowest price and saving are in the store box above (build_site.py)
            out.append(f'<section class="card xhero" data-hregion="{rg}">{body}</section>')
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

def page(path, title, desc, body, ld=None, wide=False, lang="en", alts=None, index=True):
    lds = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>\n' for x in (ld or []))
    robots = "" if index else '<meta name="robots" content="noindex,follow">\n'
    tag = "We help you find your products at the best price across all platforms."
    if lang != "en":
        tag = (bs.I18N.get(lang, {}).get("_meta") or {}).get("footer_aff") or tag
    home = "/" if lang == "en" else f"/{lang}/"
    out = (bs.head(title, desc, path, robots + FONTS + "\n" + STYLE + "\n" + lds, lang=lang, alts=alts)
           + f'''</head>
<body>
{bs.tr_html(lang, bs.TOPBAR)}
<header><div class="wrap"><a class="logo display" href="{home}"><i aria-hidden="true"></i>Butyfy</a>{bs.nav(lang, alts or "/", None if alts else [lang])}</div></header>
<main class="wrap block" style="padding-top:28px;max-width:{1100 if wide else 860}px">
{body}
{bs.ad("bottom")}
</main>
<footer><div class="wrap">{bs.footnav(lang)}<span>{tag}</span><span>© 2026 Butyfy · butyfy.com</span></div></footer>
</body>
</html>
''')
    fp = "dist" + path
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    with open(fp, "w", encoding="utf-8") as f:
        f.write(out)
    if index:
        NEW_URLS.append(SITE + path)

NEW_URLS = []
CMP_COUNT = {True: 0, False: 0}  # compare pages indexable / noindex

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
                + f'<h2 class="display" style="font-size:22px">Questions</h2><div class="faq">{faq_html}</div>')
        ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                  {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": t}} for q, t in faq]},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "Butyfy", "item": SITE + "/"},
                  {"@type": "ListItem", "position": 2, "name": "Compare", "item": SITE + "/compare/"},
                  {"@type": "ListItem", "position": 3, "name": f"{A} vs {B}"}]}]
        desc = f"{A} vs {B}: compare today's prices, price per ounce and key ingredients side by side."
        title = f"{A} vs {B}: price & ingredients | Butyfy"
        # AdSense "low value content": a comparison with no shared priced region is a thin template page.
        both = any(low(a, rg) and low(b, rg) for rg in ["US", "UK", "CA", "DE", "FR"])
        page(f"/compare/{slug}.html", title if len(title) <= 75 else f"{A} vs {B} | Butyfy", desc, body, ld=ld, index=both)
        CMP_COUNT[both] += 1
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
    import quizzes
    body = quizzes.tabs(sys.modules[__name__], "skin", "en") + '''<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Find my skincare routine</h1>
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

# ---------- 5b. basket (Emad 2026-12-16) ----------
BASKET = {
    "en": ("My basket", "Add products from any store. For each one we pick the cheapest store in your country, add up the total and show what you save. "
           "Then open each store to pay. Your basket stays on this device; no account needed.",
           ["Add products", "Tap “Add to basket” on any product.", "We find the cheapest store", "Prices from every store we compare, for your country.",
            "Pay at each store", "Open each store from here and check out there."]),
    "fr": ("Mon panier", "Ajoutez des produits de n’importe quel magasin. Pour chacun, nous trouvons le magasin le moins cher de votre pays, calculons le total et vous montrons ce que vous économisez. "
           "Ouvrez ensuite chaque magasin pour payer. Votre panier reste sur cet appareil, sans compte.",
           ["Ajoutez des produits", "Touchez « Ajouter au panier » sur un produit.", "Nous trouvons le moins cher", "Les prix de tous les magasins comparés, pour votre pays.",
            "Payez dans chaque magasin", "Ouvrez chaque magasin d’ici et payez sur son site."]),
    "es": ("Mi cesta", "Añade productos de cualquier tienda. Para cada uno buscamos la tienda más barata de tu país, sumamos el total y te mostramos cuánto ahorras. "
           "Después abre cada tienda para pagar. Tu cesta se guarda en este dispositivo, sin cuenta.",
           ["Añade productos", "Toca «Añadir a la cesta» en cualquier producto.", "Buscamos la tienda más barata", "Precios de todas las tiendas que comparamos, para tu país.",
            "Paga en cada tienda", "Abre cada tienda desde aquí y paga en su web."]),
    "de": ("Mein Warenkorb", "Legen Sie Produkte aus beliebigen Shops hinein. Für jedes Produkt finden wir den günstigsten Shop in Ihrem Land, rechnen die Summe aus und zeigen, wie viel Sie sparen. "
           "Dann öffnen Sie jeden Shop und bezahlen dort. Der Warenkorb bleibt auf diesem Gerät, ohne Konto.",
           ["Produkte hinzufügen", "Tippen Sie bei einem Produkt auf „In den Warenkorb“.", "Wir finden den günstigsten Shop", "Preise aller verglichenen Shops, für Ihr Land.",
            "In jedem Shop bezahlen", "Öffnen Sie jeden Shop von hier und bezahlen Sie dort."]),
}

def build_basket():
    for lang, (h1, intro, steps) in BASKET.items():
        if lang != "en" and lang not in bs.I18N:
            continue
        how = "".join(f'<li><strong>{e(steps[i])}</strong><span>{e(steps[i + 1])}</span></li>' for i in range(0, 6, 2))
        body = (f'<h1 class="display" style="font-size:clamp(28px,4vw,44px)">{e(h1)}</h1><p class="sub">{e(intro)}</p>'
                f'<ol class="bhow">{how}</ol><div id="basket"></div>'
                f'<p id="basket-empty" class="sub" hidden></p>')  # basket.js is added after extras.js on every page
        path = bs.lpath(lang, "/basket.html")
        page(path, f"{h1} | Butyfy", intro[:150], body, lang=lang, alts="/basket.html", index=False)
        fp = "dist" + path
        h = open(fp, encoding="utf-8").read()
        empty = {"en": "Your basket is empty. Tap “Add to basket” on any product, then come back here.",
                 "fr": "Votre panier est vide. Touchez « Ajouter au panier » sur un produit, puis revenez ici.",
                 "es": "Tu cesta está vacía. Toca «Añadir a la cesta» en cualquier producto y vuelve aquí.",
                 "de": "Ihr Warenkorb ist leer. Tippen Sie bei einem Produkt auf „In den Warenkorb“ und kommen Sie hierher zurück."}[lang]
        home = "/" if lang == "en" else f"/{lang}/"
        h = h.replace('<p id="basket-empty" class="sub" hidden></p>', f'<p id="basket-empty" class="sub" hidden>{e(empty)} <a href="{home}">Butyfy</a></p>', 1)
        open(fp, "w", encoding="utf-8").write(h)

# ---------- 6. seasonal pages ----------
def build_alerts():
    """Price alerts (2026-12-16): fill the Supabase settings into alerts.js and make /alerts.html ("My alerts").
    Off until SUPABASE_URL and SUPABASE_ANON_KEY are set (docs/price-alerts.md)."""
    if not ALERTS_ON:
        if os.path.exists("dist/alerts.js"):
            os.remove("dist/alerts.js")
        return
    js = open("static/alerts.js", encoding="utf-8").read().replace("__SB_URL__", SB_URL).replace("__SB_KEY__", SB_KEY)
    open("dist/alerts.js", "w", encoding="utf-8").write(js)
    VER["alerts.js"] = _hl.md5(js.encode()).hexdigest()[:8]
    body = ('<h1 class="display" style="font-size:clamp(28px,4vw,44px)">My price alerts</h1>'
            '<p class="sub">We email you when a product you follow gets cheaper. Tap a bell to stop an alert.</p>'
            '<p class="sub" id="xwho" style="font-weight:700;color:var(--ink)"></p>'
            '<form id="xnewpass" class="card" hidden style="display:grid;gap:8px;max-width:380px"><strong>Choose a new password</strong>'
            '<input type="password" minlength="6" autocomplete="new-password" placeholder="New password (6+ characters)" style="min-height:46px;padding:0 14px;border:1px solid var(--line);border-radius:12px;font:inherit">'
            '<button type="submit" class="xalert">Save password</button></form>'
            '<ul id="xlist" class="xalist"></ul><p id="xnone" class="sub" hidden>No alerts yet. Tap &ldquo;Notify me&rdquo; on any product.</p>'
            '<p style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" id="xlogin" class="xalert" hidden>Log in</button>'
            '<button type="button" id="xlogout" class="xalert" hidden>Log out</button></p>'
            '<p class="sub" style="font-size:13px">Your email is used only for price alerts. Delete your alerts here anytime; to delete your account, '
            'email us from the address you signed up with. <a href="/privacy.html#alerts">Privacy</a></p>')
    page("/alerts.html", "My price alerts | Butyfy", "Your Butyfy price drop alerts.", body, index=False)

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

def basket_btn(pid):
    """Add-to-basket button (static/basket.js): the basket finds the cheapest store for each product."""
    return f'<button type="button" class="xbasket" data-id="{e(pid)}" aria-pressed="false">🛒 Add to basket</button>'

def enhance_products():
    n = 0
    for p in PRODS:
        fp = f'dist/p/{p["id"]}.html'
        if not os.path.exists(fp):
            continue
        h = open(fp, encoding="utf-8").read()
        h1 = h.find("</h1>")
        if h1 > 0:
            h = h[:h1 + 5] + f'\n<div class="xrow">{heart(p["id"])}{notify_btn(p["id"])}{basket_btn(p["id"])}</div>\n{badges_html(p)}' + h[h1 + 5:]
        top = top_html(p)
        if top and '<div id="xtop"></div>' in h:
            h = h.replace('<div id="xtop"></div>', f'<div id="xtop">{top}</div>', 1)
            n += 1
        open(fp, "w", encoding="utf-8").write(h)
    return n

# ---------- 7. coupons & deals ----------
# Only official codes: the stores' own codes from Awin (scripts/awin_offers.py) and codes a store gave us
# (data/coupons-manual.csv). Amazon, Walmart and eBay don't publish codes for affiliates: we link to their
# official coupon/deal pages instead and show their real discounts and Rollback/Clearance prices.
OFFERS = json.load(open("data/offers.json", encoding="utf-8")) if os.path.exists("data/offers.json") else []
OFFERS = [o for o in OFFERS if not o.get("end") or o["end"] >= TODAY.isoformat()]
MIN_INDEX = 3  # fewer real codes than this: the page stays out of Google (thin page)
TAG = "butyfy-20"
AMAZON_COUPONS = {"US": "https://www.amazon.com/coupons", "CA": "https://www.amazon.ca/coupons", "UK": "https://www.amazon.co.uk/coupons",
                  "IE": "https://www.amazon.co.uk/coupons", "DE": "https://www.amazon.de/coupons", "FR": "https://www.amazon.fr/coupons",
                  "ES": "https://www.amazon.es/coupons", "IT": "https://www.amazon.it/coupons", "NL": "https://www.amazon.nl/deals",
                  "EU": "https://www.amazon.de/coupons"}
EBAY_DEALS = {"US": ("https://www.ebay.com/deals", "711-53200-19255-0"), "UK": ("https://www.ebay.co.uk/deals", "710-53481-19255-0"),
              "IE": ("https://www.ebay.co.uk/deals", "710-53481-19255-0"), "DE": ("https://www.ebay.de/deals", "707-53477-19255-0"),
              "CA": ("https://www.ebay.ca/deals", "706-53473-19255-0")}
EPN = os.environ.get("EPN_CAMPAIGN_ID", "5339273047")
CT = {
 "en": {"share": "Share this deal", "wa": "WhatsApp", "em": "Email", "found": "Found on Butyfy", "h1": "Beauty coupons, discount codes &amp; deals", "title": "Beauty discount codes, coupons & deals today | Butyfy",
        "desc": "Working discount codes and offers from beauty stores, plus today's real price cuts on skincare, makeup, hair care and fragrance.",
        "intro": "Real codes and offers published by the stores themselves, checked every day. Expired codes are removed automatically. We also list today&rsquo;s biggest real price cuts, so you can compare before you use a code.",
        "codes": "Discount codes and offers by store", "copy": "Copy code", "copied": "Copied", "shop": "Shop at", "ends": "Ends", "excl": "Butyfy exclusive",
        "nocodes": "No store codes for your country right now. New codes are added every day.", "allc": "Show offers for all countries",
        "big": "Today&rsquo;s biggest real discounts", "bigsub": "Prices below the store&rsquo;s usual or list price. Fake &ldquo;was&rdquo; prices are left out.",
        "wm": "Walmart Rollback &amp; Clearance", "plat": "Amazon, Walmart and eBay deals",
        "platsub": "These stores don&rsquo;t share coupon codes, so here are their official coupon and deal pages for your country.",
        "amz": "Amazon coupons: clip a coupon on Amazon and it comes off at checkout", "wml": "Walmart Rollbacks and deals", "eb": "eBay daily deals",
        "off": "off", "was": "was", "faq": "Questions",
        "q": [("Do these discount codes work?", "Yes. We only show codes the stores publish themselves, and we remove a code the day it expires. Some codes need a minimum spend or are for new customers: check the terms under each code."),
              ("Are there Amazon or Walmart coupon codes?", "Amazon and Walmart don&rsquo;t use codes for most beauty products. Amazon has clip coupons on its coupon page and Walmart has Rollback and Clearance prices. We link to both and mark Rollback prices on our product pages."),
              ("How often is this page updated?", "Every day. Prices and codes are checked each morning.")]},
 "fr": {"share": "Partager ce bon plan", "wa": "WhatsApp", "em": "E-mail", "found": "Trouvé sur Butyfy", "h1": "Codes promo beauté, coupons et bons plans", "title": "Codes promo beauté et bons plans du jour | Butyfy",
        "desc": "Codes promo et offres officielles des boutiques beauté, et les vraies baisses de prix du jour en soin, maquillage, cheveux et parfum.",
        "intro": "De vrais codes et offres publiés par les boutiques elles-mêmes, vérifiés chaque jour. Les codes expirés sont retirés automatiquement. Nous affichons aussi les plus fortes vraies baisses de prix du jour.",
        "codes": "Codes promo et offres par boutique", "copy": "Copier le code", "copied": "Copié", "shop": "Voir chez", "ends": "Jusqu&rsquo;au", "excl": "Exclusivité Butyfy",
        "nocodes": "Aucun code pour votre pays pour le moment. De nouveaux codes sont ajoutés chaque jour.", "allc": "Voir les offres de tous les pays",
        "big": "Les plus fortes vraies remises du jour", "bigsub": "Prix inférieurs au prix habituel ou conseillé. Les faux prix barrés sont exclus.",
        "wm": "Walmart Rollback et Clearance", "plat": "Bons plans Amazon, Walmart et eBay",
        "platsub": "Ces boutiques ne partagent pas de codes promo : voici leurs pages officielles de coupons et de promotions pour votre pays.",
        "amz": "Coupons Amazon : activez un coupon, la remise s&rsquo;applique au paiement", "wml": "Rollbacks et promos Walmart", "eb": "Offres du jour eBay",
        "off": "de remise", "was": "avant", "faq": "Questions",
        "q": [("Ces codes promo fonctionnent-ils ?", "Oui. Nous n&rsquo;affichons que les codes publiés par les boutiques et nous retirons un code le jour où il expire. Certains codes demandent un minimum d&rsquo;achat : lisez les conditions sous chaque code."),
              ("Existe-t-il des codes promo Amazon ?", "Amazon n&rsquo;utilise pas de codes pour la plupart des produits beauté, mais propose des coupons à activer sur sa page coupons. Nous y renvoyons directement."),
              ("À quelle fréquence la page est-elle mise à jour ?", "Chaque jour. Les prix et les codes sont vérifiés chaque matin.")]},
 "es": {"share": "Compartir esta oferta", "wa": "WhatsApp", "em": "Email", "found": "Encontrado en Butyfy", "h1": "Cupones, códigos de descuento y ofertas de belleza", "title": "Códigos de descuento y ofertas de belleza hoy | Butyfy",
        "desc": "Códigos de descuento y ofertas oficiales de tiendas de belleza, y las bajadas de precio reales de hoy en cuidado facial, maquillaje, pelo y perfume.",
        "intro": "Códigos y ofertas reales publicados por las propias tiendas, revisados cada día. Los códigos caducados se quitan automáticamente. También mostramos las mayores bajadas de precio reales de hoy.",
        "codes": "Códigos de descuento y ofertas por tienda", "copy": "Copiar código", "copied": "Copiado", "shop": "Ver en", "ends": "Hasta el", "excl": "Exclusivo Butyfy",
        "nocodes": "Ahora no hay códigos para tu país. Cada día se añaden códigos nuevos.", "allc": "Ver ofertas de todos los países",
        "big": "Los mayores descuentos reales de hoy", "bigsub": "Precios por debajo del precio habitual o de referencia. Los falsos precios tachados no aparecen.",
        "wm": "Walmart Rollback y Clearance", "plat": "Ofertas de Amazon, Walmart y eBay",
        "platsub": "Estas tiendas no comparten códigos, así que aquí tienes sus páginas oficiales de cupones y ofertas para tu país.",
        "amz": "Cupones de Amazon: activa un cupón y se descuenta al pagar", "wml": "Rollbacks y ofertas de Walmart", "eb": "Ofertas del día de eBay",
        "off": "de descuento", "was": "antes", "faq": "Preguntas",
        "q": [("¿Funcionan estos códigos?", "Sí. Solo mostramos códigos publicados por las tiendas y quitamos cada código el día que caduca. Algunos piden un gasto mínimo: revisa las condiciones bajo cada código."),
              ("¿Hay códigos de descuento de Amazon?", "Amazon no usa códigos para la mayoría de productos de belleza, pero tiene cupones que se activan en su página de cupones. Te enlazamos a ella."),
              ("¿Cada cuánto se actualiza la página?", "Cada día. Los precios y los códigos se revisan cada mañana.")]},
 "de": {"share": "Angebot teilen", "wa": "WhatsApp", "em": "E-Mail", "found": "Gefunden auf Butyfy", "h1": "Beauty-Gutscheine, Rabattcodes &amp; Angebote", "title": "Beauty-Rabattcodes, Gutscheine & Angebote heute | Butyfy",
        "desc": "Offizielle Rabattcodes und Angebote von Beauty-Shops und die echten Preissenkungen von heute bei Pflege, Make-up, Haarpflege und Parfum.",
        "intro": "Echte Codes und Angebote, die die Shops selbst veröffentlichen, täglich geprüft. Abgelaufene Codes werden automatisch entfernt. Dazu zeigen wir die größten echten Preissenkungen von heute.",
        "codes": "Rabattcodes und Angebote nach Shop", "copy": "Code kopieren", "copied": "Kopiert", "shop": "Zu", "ends": "Bis", "excl": "Exklusiv bei Butyfy",
        "nocodes": "Gerade keine Codes für dein Land. Jeden Tag kommen neue Codes dazu.", "allc": "Angebote aller Länder zeigen",
        "big": "Die größten echten Rabatte heute", "bigsub": "Preise unter dem üblichen oder empfohlenen Preis. Falsche Streichpreise sind ausgeschlossen.",
        "wm": "Walmart Rollback &amp; Clearance", "plat": "Angebote bei Amazon, Walmart und eBay",
        "platsub": "Diese Shops teilen keine Rabattcodes. Hier sind ihre offiziellen Gutschein- und Angebotsseiten für dein Land.",
        "amz": "Amazon-Coupons: Coupon aktivieren, der Rabatt wird an der Kasse abgezogen", "wml": "Walmart Rollbacks und Angebote", "eb": "eBay Tagesangebote",
        "off": "Rabatt", "was": "statt", "faq": "Fragen",
        "q": [("Funktionieren diese Rabattcodes?", "Ja. Wir zeigen nur Codes, die die Shops selbst veröffentlichen, und entfernen einen Code am Tag seines Ablaufs. Manche Codes gelten erst ab einem Mindestbestellwert: siehe Bedingungen unter jedem Code."),
              ("Gibt es Amazon-Rabattcodes?", "Amazon nutzt für die meisten Beauty-Produkte keine Codes, bietet aber Coupons zum Aktivieren auf seiner Coupon-Seite. Wir verlinken direkt dorthin."),
              ("Wie oft wird die Seite aktualisiert?", "Jeden Tag. Preise und Codes werden jeden Morgen geprüft.")]},
}

def skey(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())

def store_slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")

def amz(u):
    return u + ("&" if "?" in u else "?") + "tag=" + TAG

def ebay_link(rg):
    u, rot = EBAY_DEALS[rg]
    return f"{u}?mkcid=1&mkrid={rot}&campid={EPN}&toolid=10001&mkevt=1"

def offer_card(o, t, show_store=True):
    rgs = " ".join(o.get("regions") or [])
    end = ""
    if o.get("end"):
        try:
            end = f'<span class="cend">{t["ends"]} {date.fromisoformat(o["end"]).strftime("%d.%m.%Y")}</span>'
        except ValueError:
            pass
    code = (f'<span class="ccode"><b>{e(o["code"])}</b><button type="button" class="ccopy" data-code="{e(o["code"])}" data-done="{t["copied"]}">{t["copy"]}</button></span>'
            if o.get("code") else "")
    excl = f'<span class="cx">{t["excl"]}</span>' if o.get("exclusive") else ""
    terms = f'<span class="cterms">{e(o["terms"][:220])}</span>' if o.get("terms") else ""
    title = o.get("title") or o.get("desc") or ""
    msg = f'{o["store"]}: {html.unescape(title[:120])}' + (f' – code {o["code"]}' if o.get("code") else "")
    link = f'{SITE}/coupons/{store_slug(o["store"])}.html'
    q = urllib.parse.quote
    share = (f'<span class="cshare">{t["share"]}: <a href="https://wa.me/?text={q(msg + " " + link)}" target="_blank" rel="noopener">{t["wa"]}</a>'
             f' · <a href="mailto:?subject={q(o["store"] + " – " + html.unescape(title[:80]))}&amp;body={q(msg + chr(10) + t["found"] + ": " + link)}">{t["em"]}</a></span>')
    return (f'<div class="coupon" data-rg="{e(rgs)}">' + (f'<span class="cstore">{e(o["store"])}</span>' if show_store else "")
            + f'{excl}<span class="ctitle">{e(title[:160])}</span>{code}{terms}{end}'
            f'<a class="cgo" data-store="{e(o["store"])}" href="{e(o["url"])}" rel="sponsored nofollow noopener" target="_blank">{t["shop"]} {e(o["store"])} →</a>{share}</div>')

def real_discounts():
    """(region, pct, product, offer): store price at least 10% under its own was/list price, not flagged fake."""
    out = []
    for p in PRODS:
        for rg, offs in (p.get("offers") or {}).items():
            if rg not in bs.REGIONS:
                continue
            for o in offs:
                pr, was = o.get("price"), o.get("was")
                if not pr or not was or was <= pr * 1.1 or was > pr * 4:
                    continue
                if (o.get("deal") or {}).get("fake"):
                    continue
                out.append((rg, round((1 - pr / was) * 100), p, o))
    out.sort(key=lambda x: (-x[1], RANK(x[2])))
    return spread(out, key=lambda x: x[2]["brand"])

def deal_tiles(items, t, per_rg=40):
    tiles, per, seen = [], {}, set()
    for rg, pct, p, o in items:
        if per.get(rg, 0) >= per_rg or (rg, p["id"]) in seen:
            continue
        per[rg] = per.get(rg, 0) + 1; seen.add((rg, p["id"]))
        tag = f'{e(o["tag"])} · ' if o.get("tag") else ""
        tiles.append(tile(p, f'<span class="flag">{tag}{pct}% {t["off"]} · {e(o["source"])} · {t["was"]} {e(bs.money(o["was"], rg))}</span>', only=rg))
    return tiles

def platform_box(t):
    rows = []
    for rg in bs.REGIONS:
        links = [f'<a href="{e(amz(AMAZON_COUPONS[rg]))}" rel="sponsored nofollow noopener" target="_blank">{t["amz"]}</a>'] if rg in AMAZON_COUPONS else []
        if rg == "US":
            links.append(f'<a href="https://www.walmart.com/shop/deals" rel="nofollow noopener" target="_blank">{t["wml"]}</a>')
        if rg in EBAY_DEALS:
            links.append(f'<a href="{e(ebay_link(rg))}" rel="sponsored nofollow noopener" target="_blank">{t["eb"]}</a>')
        rows.append(f'<ul class="cplat" data-rg="{rg}">' + "".join(f"<li>{l}</li>" for l in links) + "</ul>")
    return f'<h2 class="display">{t["plat"]}</h2><p class="sub">{t["platsub"]}</p>' + "".join(rows)

def faq_ld(t):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": html.unescape(a)}} for q, a in t["q"]]}

def offers_by_store():
    by = {}
    for o in OFFERS:
        by.setdefault(o["store"], []).append(o)
    for v in by.values():
        v.sort(key=lambda o: (o.get("source") != "store", not o.get("code"), o.get("end") or "9999"))
    return dict(sorted(by.items(), key=lambda kv: (-sum(1 for o in kv[1] if o.get("code")), kv[0].lower())))

def build_coupons():
    by = offers_by_store()
    disc = real_discounts()
    walm = [x for x in disc if x[3].get("tag") and x[3].get("source") == "Walmart"]
    index = len(OFFERS) >= MIN_INDEX
    langs = ["en"] + list(bs.I18N)
    for lang in langs:
        t = CT.get(lang, CT["en"])
        cards = []
        for store, offs in by.items():
            sp = f"/coupons/{store_slug(store)}.html"
            cards.append(f'<section class="cgroup" data-rg="{e(" ".join(sorted({r for o in offs for r in o["regions"]})))}">'
                         f'<h3><a href="{sp}">{e(store)}</a></h3><div class="cgrid">{"".join(offer_card(o, t, False) for o in offs[:6])}</div></section>')
        body = (f'<h1 class="display" style="font-size:clamp(28px,4vw,44px)">{t["h1"]}</h1><p class="sub">{t["intro"]}</p>'
                f'<h2 class="display">{t["codes"]}</h2>'
                + "".join(cards)
                + f'<p class="sub cnone" hidden>{t["nocodes"]}</p><p><button type="button" class="call" hidden>{t["allc"]}</button></p>'
                + (f'<h2 class="display">{t["wm"]}</h2>' + grid(deal_tiles(walm, t, 24)) if walm else "")
                + (f'<h2 class="display">{t["big"]}</h2><p class="sub">{t["bigsub"]}</p>' + grid(deal_tiles(disc, t)) if disc else "")
                + platform_box(t)
                + f'<h2 class="display">{t["faq"]}</h2>' + "".join(f"<h3>{e(q)}</h3><p>{a}</p>" for q, a in t["q"]))
        path = bs.lpath(lang, "/coupons.html")
        page(path, t["title"], t["desc"], body, ld=[crumbs("Coupons", path), faq_ld(t)], wide=True, lang=lang, alts="/coupons.html", index=index)
    # one page per store with codes: "<store> discount code" searches
    month = TODAY.strftime("%B %Y")
    t = CT["en"]
    for store, offs in by.items():
        sk = skey(store)
        prods = [(rg, p, o) for p in PRODS for rg, ol in (p.get("offers") or {}).items() if rg in bs.REGIONS
                 for o in ol if o.get("price") and skey(o.get("source")) == sk]
        prods.sort(key=lambda x: RANK(x[1]))
        seen, tiles = set(), []
        for rg, p, o in spread(prods, key=lambda x: x[1]["brand"]):
            if p["id"] in seen or len(tiles) >= 24:
                continue
            seen.add(p["id"]); tiles.append(tile(p))
        ncode = sum(1 for o in offs if o.get("code"))
        body = (f'<p class="sub"><a href="/coupons.html">← All coupons &amp; deals</a></p>'
                f'<h1 class="display" style="font-size:clamp(28px,4vw,44px)">{e(store)} discount codes &amp; offers</h1>'
                f'<p class="sub">{len(offs)} official {"offer" if len(offs) == 1 else "offers"} from {e(store)}'
                + (f", {ncode} with a code" if ncode else "") + f", checked {TODAY.strftime('%d %B %Y')}. Expired codes are removed automatically.</p>"
                f'<div class="cgrid">{"".join(offer_card(o, t, False) for o in offs)}</div>'
                + (f'<h2 class="display">Popular at {e(store)}</h2><p class="sub">Compare these prices with other stores before you use a code.</p>' + grid(tiles) if tiles else ""))
        page(f"/coupons/{store_slug(store)}.html", f"{store} discount codes & offers {month} | Butyfy",
             f"Official {store} discount codes and offers for {month}, checked daily, plus {store} prices compared with other stores.",
             body, ld=[crumbs(f"{store} coupons", f"/coupons/{store_slug(store)}.html")], index=index)
    return len(OFFERS), len(by), len(disc), len(walm)

def coupons_on_products():
    """Box under the prices on a product page: codes for the stores selling it."""
    by = {}
    for o in OFFERS:
        by.setdefault(skey(o["store"]), []).append(o)
    if not by:
        return 0
    n, t = 0, CT["en"]
    for p in PRODS:
        where = {}  # store -> regions where this product lists it
        for rg, ol in (p.get("offers") or {}).items():
            for o in ol:
                where.setdefault(skey(o.get("source")), set()).add(rg)
        offs = []
        for s, rgs in where.items():
            for o in by.get(s, []):
                shown = [r for r in o["regions"] if r in rgs]
                if shown:  # only where the page lists that store
                    offs.append({**o, "regions": shown})
        if not offs:
            continue
        offs.sort(key=lambda o: (not o.get("code"), o["store"]))
        offs = offs[:4]
        fp = f'dist/p/{p["id"]}.html'
        if not os.path.exists(fp):
            continue
        h = open(fp, encoding="utf-8").read()
        rs = h.find('<div id="regions"')
        end = close_div(h, rs) if rs > 0 else -1
        if end <= 0:
            continue
        box = (f'\n<section class="pcoupons" data-rg="{e(" ".join(sorted({r for o in offs for r in o["regions"]})))}"><h2 class="display" style="font-size:20px">Discount codes for these stores</h2>'
               f'<div class="cgrid">{"".join(offer_card(o, t) for o in offs)}</div>'
               f'<p class="sub" style="font-size:14px"><a href="/coupons.html">All coupons &amp; deals</a></p></section>')
        open(fp, "w", encoding="utf-8").write(h[:end] + box + h[end:])
        n += 1
    return n

STRIP = {"en": [("/price-drops.html", "Today’s price drops"), ("/coupons.html", "Coupons & codes"), ("/routine.html", "Find my routine"), ("/compare/", "Compare products"),
                ("/valentines-day-beauty-gifts.html", "Valentine’s gifts"), ("/gifts-under-25.html", "Gifts under 25"), ("/january-sales-beauty-deals.html", "January sales"), ("/saved.html", "♡ Saved")],
         "fr": ["Baisses de prix du jour", "Codes promo", "Ma routine idéale", "Comparer des produits", "Cadeaux Saint-Valentin", "Cadeaux à moins de 25 €", "Soldes de janvier", "♡ Mes favoris"],
         "es": ["Bajadas de precio de hoy", "Cupones y códigos", "Mi rutina ideal", "Comparar productos", "Regalos San Valentín", "Regalos por menos de 25 €", "Rebajas de enero", "♡ Guardados"],
         "de": ["Preissenkungen heute", "Gutscheine & Codes", "Meine Pflegeroutine", "Produkte vergleichen", "Valentinstag-Geschenke", "Geschenke unter 25 €", "Januar-Sale", "♡ Gemerkt"]}
BWORD = {"en": "My basket", "fr": "Mon panier", "es": "Mi cesta", "de": "Mein Warenkorb"}
CWORD = {"en": "Coupons", "fr": "Codes promo", "es": "Cupones", "de": "Gutscheine"}
NAVWORD = {"en": "Price drops", "fr": "Baisses de prix", "es": "Bajadas de precio", "de": "Preissenkungen"}

# Version tags so browsers load new CSS/JS right after a deploy (GitHub Pages caches files for 10 minutes,
# and some browsers keep them longer).
import hashlib as _hl
VER = {f: _hl.md5(open("static/" + f, "rb").read()).hexdigest()[:8] for f in ("extras.css", "extras.js", "basket.js")}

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
            home = fn == "index.html" and '<div id="grid"' in h
            # Home pages carry this CSS inline: one request less before the first view on phones.
            h = h.replace("</head>", ("<style>" + open("static/extras.css", encoding="utf-8").read() + "</style>\n</head>") if home
                          else f'<link rel="stylesheet" href="/extras.css?v={VER["extras.css"]}">\n</head>', 1)
            # Saved and Basket links are in the page from the start (extras.js and basket.js only add the counts):
            # adding them later made the menu wrap and pushed the whole page down.
            bw = {"fr": "Panier", "es": "Cesta", "de": "Warenkorb"}.get(lang, "Basket"); bh = bs.lpath(lang, "/basket.html") if lang in bs.I18N else "/basket.html"
            links = ('<a id="xsavednav" href="/saved.html" aria-label="Saved products">♡<span class="xl">&nbsp;Saved</span></a>'
                     f'<a id="xbasketnav" href="{bh}" aria-label="{bw}">🛒<span class="xl">&nbsp;{bw}</span></a>')
            h = re.sub(r'(<nav aria-label="Main">.*?)(<span class="langs"|</nav>)', lambda m: m.group(1) + links + m.group(2), h, count=1, flags=re.S)
            h = re.sub(r'(<nav aria-label="Main">)', r'\1<a href="/price-drops.html">' + NAVWORD.get(lang, NAVWORD["en"]) + "</a>", h, count=1)
            h = re.sub(r'(<nav aria-label="Footer">.*?)</nav>', lambda m: m.group(1) + '<a href="/price-drops.html">Price drops</a>'
                       + f'<a href="{bs.lpath(lang, "/coupons.html") if lang in bs.I18N else "/coupons.html"}">{e(CWORD.get(lang, CWORD["en"]))}</a><a href="/compare/">Compare</a>'
                       '<a href="/routine.html">Routine quiz</a><a href="/beauty-price-index.html">Price Index</a><a href="/viral-beauty-products.html">Viral products</a><a href="/beauty-dupes-under-15.html">Dupes</a>'
                       '<a href="/is-this-sale-real.html">Sale checker</a><a href="/beauty-sale-calendar.html">Sale calendar</a><a href="/price-box.html">For bloggers</a><a href="/saved.html">Saved</a>'
                       + f'<a href="{bs.lpath(lang, "/basket.html") if lang in bs.I18N else "/basket.html"}">{e(BWORD.get(lang, BWORD["en"]))}</a></nav>', h, count=1, flags=re.S)
            if fn == "index.html" and '<div id="grid"' in h:
                labels = [t for _, t in STRIP["en"]] if lang not in STRIP or lang == "en" else STRIP[lang]
                strip = '<nav class="xstrip" aria-label="Shortcuts">' + "".join(f'<a href="{bs.lpath(lang, u) if u == "/coupons.html" and lang in bs.I18N else u}">{e(t)}</a>' for (u, _), t in zip(STRIP["en"], labels)) + "</nav>"
                h = h.replace('<div id="grid"', strip + '<div id="grid"', 1)
            h = h.replace("</body>", f'<script src="/extras.js?v={VER["extras.js"]}" defer></script>\n<script src="/basket.js?v={VER["basket.js"]}" defer></script>\n'
                          + (f'<script src="/alerts.js?v={VER["alerts.js"]}" defer></script>\n' if "alerts.js" in VER else "") + '</body>', 1)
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
    # sitemap.xml is an index; tool pages go in the "pages" child sitemap (no lastmod: it would change every build)
    fn = "dist/sitemap-pages.xml" if os.path.exists("dist/sitemap-pages.xml") else "dist/sitemap.xml"
    sm = open(fn, encoding="utf-8").read()
    add = "".join(f"<url><loc>{u}</loc></url>\n" for u in NEW_URLS)
    open(fn, "w", encoding="utf-8").write(sm.replace("</urlset>", add + "</urlset>"))
    with open("dist/llms.txt", "a", encoding="utf-8") as f:
        f.write(f"\n## Tools\n\n- [Today's price drops]({SITE}/price-drops.html): beauty products that just got cheaper\n"
                f"- [Find my skincare routine]({SITE}/routine.html): 3-question quiz, picks by skin type and budget\n"
                f"- [Find my hair routine]({SITE}/routine-hair.html): 3-question quiz, shampoo to leave-in by hair type, concern and budget\n"
                f"- [Find my body care routine]({SITE}/routine-body.html): 3-question quiz, body wash to sunscreen by skin type and budget\n"
                f"- [Compare products]({SITE}/compare/): head-to-head price and ingredient comparisons\n"
                + (f"- [Beauty coupons & discount codes]({SITE}/coupons.html): official store codes and offers, checked daily\n" if len(OFFERS) >= MIN_INDEX else "") +
                f"- [Valentine's Day beauty gifts]({SITE}/valentines-day-beauty-gifts.html)\n- [Beauty gifts under 25]({SITE}/gifts-under-25.html)\n"
                f"- [January sales beauty deals]({SITE}/january-sales-beauty-deals.html)\n"
                f"- [Beauty Price Index]({SITE}/beauty-price-index.html): how much the same beauty product's price differs between US stores, free CSV\n"
                f"- [Viral beauty products]({SITE}/viral-beauty-products.html): TikTok-famous products with today's cheapest store\n"
                f"- [Beauty dupes under $15]({SITE}/beauty-dupes-under-15.html): famous products next to cheaper ones, with today's US prices\n"
                f"- [Is this beauty sale real?]({SITE}/is-this-sale-real.html): today's price against the price history we've recorded\n"
                f"- [US beauty sale calendar]({SITE}/beauty-sale-calendar.html): when Ulta, Sephora and Amazon usually hold sales\n"
                f"- [Free price box for bloggers]({SITE}/price-box.html): embed today's US prices for any product\n")

def main():
    nd = build_price_drops()
    pairs = build_compare()
    build_routine()
    import quizzes
    quizzes.build(sys.modules[__name__])  # hair + body quizzes, EN/FR/ES/DE
    import growth_pages
    growth_pages.build(sys.modules[__name__])  # Beauty Price Index, viral products, social posts (2026-12-21)
    import growth2
    growth2.build(sys.modules[__name__])  # price box for bloggers, sale checker, dupes under $15, sale calendar (2026-12-26)
    build_saved()
    build_basket()
    build_seasonal()
    nh = enhance_products()
    build_alerts()
    nc = build_coupons()
    npc = coupons_on_products()
    skimlinks(list(NEW_URLS) + [SITE + "/saved.html"])
    links_everywhere()
    sitemap()
    print(f"Extras: {len(pairs)} comparison pages ({CMP_COUNT[True]} indexable, {CMP_COUNT[False]} noindex: no shared price), {nd} price drops, {nh} product price boxes, "
          f"{sum(1 for p in PRODS if any(badges(p)))} products with ingredient badges, quiz, saved list, 3 seasonal pages")
    print(f"Coupons: {nc[0]} codes/offers from {nc[1]} stores, {nc[2]} real discounts, {nc[3]} Walmart Rollback/Clearance, "
          f"codes on {npc} product pages" + ("" if nc[0] >= MIN_INDEX else " (page not indexed yet: too few codes)"))

if __name__ == "__main__":
    main()
