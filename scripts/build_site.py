"""Build the Butyfy site into dist/ for GitHub Pages.

Makes: index.html, one SEO page per product (p/<id>.html), sitemap.xml,
robots.txt (open to Google and AI crawlers), llms.txt, CNAME, data/products.json.
Run: python scripts/build_site.py   (reads src/index.html and data/products.json)
"""
import html, json, os, re, shutil, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from taxonomy import sub_for, sub_order
import product_info as PI
from datetime import date

SITE = "https://butyfy.com"
ADSENSE_CLIENT = os.environ.get("ADSENSE_CLIENT") or "ca-pub-6187113374193637"
GA_ID = os.environ.get("GA_ID") or "G-5PMDB1RTZR"
SKIMLINKS_JS = os.environ.get("SKIMLINKS_JS") or "https://s.skimresources.com/js/314335X1803134.skimlinks.js"  # Google Analytics 4 measurement ID  # e.g. ca-pub-1234567890123456, set after approval
REGIONS = {"US": ("United States", "USD", "$"), "UK": ("United Kingdom", "GBP", "£"),
           "DE": ("Germany", "EUR", "€"), "FR": ("France", "EUR", "€"), "ES": ("Spain", "EUR", "€"), "IT": ("Italy", "EUR", "€"),
           "NL": ("Netherlands", "EUR", "€"), "IE": ("Ireland", "EUR", "€"),
           "EU": ("Other Europe", "EUR", "€"), "CA": ("Canada", "CAD", "C$"),
           "EG": ("Egypt", "EGP", "EGP "), "SA": ("Saudi Arabia", "SAR", "SAR "), "AE": ("United Arab Emirates", "AED", "AED "), "IQ": ("Iraq", "IQD", "IQD ")}
PAUSED = {r for r in os.environ.get("PAUSED_REGIONS", "EG,SA,AE,IQ").split(",") if r}
REGIONS_ALL = dict(REGIONS)
REGIONS = {k: v for k, v in REGIONS.items() if k not in PAUSED}

# Shop-by collections like Cult Beauty's menu (Korean Beauty, Men, Gifts & Sets, Trending). A product keeps its main category.
KBEAUTY = set("COSRX|Beauty of Joseon|Anua|Round Lab|Skin1004|Torriden|Innisfree|Some By Mi|Medicube|Laneige|Dr. Jart+|Sulwhasoo|Biodance|Etude|Missha|Klairs|Banila Co|Purito|Mixsoon|Isntree|Neogen|Peripera|rom&nd|Holika Holika|TonyMoly|Mediheal|I'm From|Abib|Goodal|Aestura|Illiyoon|Hanyul|Pyunkang Yul|Benton|Heimish|Ma:nyo|Numbuzin|Axis-Y|Haruharu Wonder|Tirtir|Clio|Amuse|Hince|Krave Beauty|Then I Met You".split("|"))
GIFT_RE = re.compile(r"\b(set|kit|gift|trio|advent|collection|discovery|coffret|bundle)\b", re.I)
MEN_RE = re.compile(r"\b(men|men's|mens|for him|beard|homme|aftershave|after shave|cologne for men)\b", re.I)
MEN_BRANDS = {"Old Spice", "Gillette", "Every Man Jack", "Harry's", "Bulldog", "Cremo", "Dr. Squatch", "Jack Black", "Baxter of California"}
def collections_for(p):
    c = []
    if p["brand"] in KBEAUTY: c.append("kbeauty")
    name = p["name"]
    if (MEN_RE.search(name) or p["brand"] in MEN_BRANDS or (p["cat"] == "frag" and p.get("sub") == "Men")) and not re.search(r"women", name, re.I): c.append("men")
    if GIFT_RE.search(name): c.append("gifts")
    if (p.get("rank") or 999) <= 8: c.append("trending")
    return c

CATS = {"skin": "Skincare", "makeup": "Makeup", "hair": "Haircare", "frag": "Fragrance", "body": "Bodycare", "acc": "Accessories"}
e = html.escape

def pin_img(slug, title):
    """Pinterest-size image at the end of an English guide, so the guide can be saved to Pinterest."""
    if not os.path.exists(f"static/pin-{slug}.jpg"):
        return ""
    return (f'<figure style="margin:32px 0;text-align:center"><img src="/pin-{slug}.jpg" alt="{e(title)} - Butyfy" '
            f'width="300" height="450" loading="lazy" style="border-radius:12px;max-width:100%;height:auto" data-pin-description="{e(title)} - compare prices on butyfy.com"></figure>') + tip_imgs(slug)

TIPS = json.load(open("data/pinterest-tips.json", encoding="utf-8")) if os.path.exists("data/pinterest-tips.json") else {}
def tip_imgs(slug):
    """Quick-tip graphics (also posted to Pinterest) under the matching English guide."""
    return "".join(f'<h2>Quick tip: {e(t["title"])}</h2><figure style="margin:16px 0 32px;text-align:center"><img src="/{t["slug"]}.jpg" alt="{e(t["title"])} - Butyfy tip" '
                   f'width="300" height="450" loading="lazy" style="border-radius:12px;max-width:100%;height:auto"></figure>' for t in TIPS.get(slug, []))

def head(title, desc, path, extra="", lang="en", alts=None):
    ads = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>\n'
           if ADSENSE_CLIENT else "")
    if GA_ID:
        ads = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>\n'
               f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA_ID}');</script>\n") + ads
    return f"""<!doctype html>
<html lang="{lang}"{' dir="rtl"' if I18N.get(lang, {}).get("_meta", {}).get("dir") == "rtl" else ""}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE}{path}">{hreflang(alts)}
<meta property="og:type" content="website"><meta property="og:site_name" content="Butyfy">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{SITE}{path}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest"><meta name="theme-color" content="#D6336C">
<meta name="impact-site-verification" value="c83f2884-45de-430f-b487-4d1881c400c5">
<meta name="fo-verify" content="09a6cde8-1001-4456-8e5d-9a7844f705cb" />
{ads}<script src="/pb.js" defer></script>
{extra}"""

# Languages: English is the main site; French and Spanish live under /fr/ and /es/ (data/i18n.json + pages/<lang>/*.md).
TOPBAR = '<div class="topbar" style="background:var(--accent,#C42563);color:#fff;text-align:center;font-size:14px;font-weight:600;line-height:1.35;padding:8px 12px;min-height:36px;box-sizing:border-box">We help you find your products at the best price across all platforms.</div>'
I18N = json.load(open("data/i18n.json", encoding="utf-8")) if os.path.exists("data/i18n.json") else {}
# Emad 2026-12-10: Arabic site paused (files kept in pages/ar and data/i18n.json). Old /ar/ URLs redirect
# to English. Set PAUSED_LANGS="" to bring it back.
PAUSED_LANGS = {l for l in os.environ.get("PAUSED_LANGS", "ar").split(",") if l}
for _l in PAUSED_LANGS:
    I18N.pop(_l, None)
LANG_NAMES = {"en": "EN", "fr": "FR", "es": "ES", "de": "DE", "ar": "عربي"}

def lpath(lang, path):
    """/guides.html -> /fr/guides.html"""
    return path if lang == "en" else f"/{lang}{path}"

def hreflang(alts):
    if not alts:
        return ""
    out = "".join(f'\n<link rel="alternate" hreflang="{l}" href="{SITE}{lpath(l, alts)}">' for l in ["en"] + list(I18N))
    return out + f'\n<link rel="alternate" hreflang="x-default" href="{SITE}{alts}">'

def langs_html(cur, path, avail=None):
    """Language switch linking to the same page in each language (falls back to that language's home page)."""
    links = []
    for l in ["en"] + list(I18N):
        href = lpath(l, path) if (avail is None or l in avail) else lpath(l, "/")
        links.append(f'<a href="{href}" hreflang="{l}" lang="{l}"' + (' aria-current="true"' if l == cur else "") + f'>{LANG_NAMES.get(l, l.upper())}</a>')
    return '<span class="langs">' + "".join(links) + "</span>"

def tr_html(lang, text):
    for a, b in (I18N.get(lang, {}).get("html") or []):
        text = text.replace(a, b)
    return text

SIZE_RE = re.compile(r"(?<![\d.,(])(\d+(?:[.,]\d+)?)\s*(fl\.?\s*oz|oz|ml)\b(?!\s*\()", re.I)
def sizes(n):
    """Show sizes in both units: "16 oz" -> "16 oz (473 ml)", "200 ml" -> "200 ml (6.8 oz)"."""
    def f(m):
        v, u = m.group(1), m.group(2)
        x = float(v.replace(",", "."))
        if not x:
            return m.group(0)
        if "oz" in u.lower():
            return f"{v} oz ({round(x * 29.5735)} ml)"
        o = round(x / 29.5735, 1)
        return f"{v} ml ({int(o) if o == int(o) else o} oz)"
    return SIZE_RE.sub(f, n)

def money(v, region):
    return f"{REGIONS[region][2]}{v:,.2f}"

def unit_price(price, size, region):
    """Price per fl oz / oz in the US and Canada, per 100 ml / 100 g elsewhere."""
    if price is None or not size or not size.get("v"):
        return ""
    if region in ("US", "CA"):
        oz = size["v"] / (28.3495 if size["u"] == "g" else 29.5735)
        return f'{money(price / oz, region)} / {"oz" if size["u"] == "g" else "fl oz"}'
    return f'{money(price / size["v"] * 100, region)} / 100 {size["u"]}'

def deal_flag(o, rg):
    """Badge from the price history: fake discount, lowest in 90 days, % under or over the usual price."""
    d = o.get("deal") or {}
    if d.get("fake"):
        return (f'<span class="flag bad" title="Butyfy price history">Fake sale? The store says it was {money(d["fake"]["was"], rg)}, '
                f'but it cost at most {money(d["fake"]["max90"], rg)} here in the last 90 days</span>')
    if d.get("low90"):
        return f'<span class="flag">Lowest price in 90 days</span>'
    if d.get("drop"):
        return f'<span class="flag">{d["drop"]}% below its usual {money(d["usual"], rg)}</span>'
    if d.get("high"):
        return f'<span class="flag info">{d["high"]}% above its usual {money(d["usual"], rg)}</span>'
    return ""

def trust_note(o):
    """Seller trust: eBay seller rating, and a warning when a marketplace price is far below other stores."""
    t = o.get("trust") or {}
    s = t.get("seller")
    chk = t.get("check")
    if chk == "low-rating":
        return f'<span class="sig" style="color:#B03A2E">Check the seller first: {s["p"]:g}% positive ratings</span>'
    if chk == "new-seller":
        return f'<span class="sig" style="color:#B03A2E">Check the seller first: only {s["n"]} ratings</span>'
    if chk == "too-cheap":
        return '<span class="sig" style="color:#B03A2E">Much cheaper than other stores: check the seller and reviews before buying</span>'
    if s:
        return f'<span class="sig">Seller: {s["p"]:g}% positive, {s["n"]:,} ratings</span>'
    return ""

def door_price(o, rg):
    """Short shipping line from data/stores.json: free shipping or not, the real total when the fee is known,
    plus sales tax (US, Canada; UK and Europe prices include VAT)."""
    if o.get("price") is None:
        return ""
    sh = o.get("ship") or {}
    tax = " · + sales tax" if rg in ("US", "CA") else ""
    ff, fee = sh.get("free_from"), sh.get("fee")
    if ff == 0:
        t = f'Free shipping ({sh["note"]})' if sh.get("note") else "Free shipping"
    elif ff is not None and o["price"] >= ff:
        t = "Free shipping"
    elif ff is not None and fee is not None:
        t = f'At your door: {money(o["price"] + fee, rg)} ({money(fee, rg)} shipping, free from {money(ff, rg)})'
    elif ff is not None:
        t = f'+ shipping (free from {money(ff, rg)})'
    else:
        return f'<span class="sig">{"+ shipping and tax at checkout" if tax else "VAT included, + shipping"}</span>'
    return f'<span class="sig">{e(t + tax)}</span>'

def wait_html(w):
    """'Buy now or wait?' box for one region."""
    if not w:
        return ""
    if w.get("why") == "low":
        return '<p class="advice"><strong>Buy now or wait?</strong> Good time to buy: this is one of its lowest prices in the last 90 days.</p>'
    if w.get("why") == "high":
        return f'<p class="advice"><strong>Buy now or wait?</strong> It costs about {w["pct"]}% more than usual right now. If you can wait, the price often comes back down.</p>'
    if w.get("event"):
        ly = f' Last year this product was about {w["ly"]}% cheaper during it.' if w.get("ly") else ""
        if w.get("now"):
            return f'<p class="advice"><strong>Sale on now?</strong> {e(w["event"])}: usually on around this time, for about {w["ends"]} more days. Check the stores below for sale prices.{ly}</p>'
        d = w["days"]
        return f'<p class="advice"><strong>Buy now or wait?</strong> Next big sale: {e(w["event"])}, usually in about {d} {"day" if d == 1 else "days"}. If you are not in a hurry, it may be worth waiting.{ly}</p>'
    return ""

FORM = "https://docs.google.com/forms/d/e/1FAIpQLSep87vCXJ_NKR_T5prqxwJVhqGTq9BnsAjCS_B9Gz8kbrb-7w/viewform?usp=pp_url&entry.864535522="
ADS = json.load(open("data/ads.json", encoding="utf-8")) if os.path.exists("data/ads.json") else {}
DUPES = json.load(open("data/dupes.json", encoding="utf-8")) if os.path.exists("data/dupes.json") else {}
NAV = '<nav aria-label="Main"><a href="/">Deals</a><a href="/brands.html">Brands</a><a href="/guides.html">Guides</a><a href="/how-it-works.html">How it works</a><!--LANGS--></nav>'
FOOTNAV = '<nav aria-label="Footer"><a href="/all-products.html">All products</a><a href="/brands.html">Brands</a><a href="/guides.html">Guides</a><a href="/how-it-works.html">How it works</a><a href="/about.html">About</a><a href="/privacy.html">Privacy &amp; cookies</a></nav>'

def nav(lang="en", path="/", avail=None):
    n = NAV.replace("<!--LANGS-->", langs_html(lang, path, avail))
    if lang != "en":
        for pg in ("/guides.html", "/how-it-works.html", '"/"'):
            n = n.replace(f'href="{pg}"' if pg[0] == "/" else f"href={pg}", f'href="/{lang}{pg}"' if pg[0] == "/" else f'href="/{lang}/"')
        n = tr_html(lang, n)
    return n

def footnav(lang="en"):
    if lang == "en":
        return FOOTNAV
    n = FOOTNAV
    for pg in ("/guides.html", "/how-it-works.html", "/about.html", "/privacy.html"):
        n = n.replace(f'href="{pg}"', f'href="/{lang}{pg}"')
    return tr_html(lang, n)

def ad(name):
    """A real AdSense unit when its slot ID is set in data/ads.json, otherwise nothing (Auto ads fill the page)."""
    slot = (ADS.get(name) or ADS.get("default") or "").strip()  # one "default" unit can fill every slot
    if not (ADSENSE_CLIENT and slot):
        # Until AdSense units exist: partner banners (static/pb.js) for the shopper's country.
        pb = {"product": "wide", "bottom": "wide", "feed": "wide", "rail1": "tall", "rail2": "box"}.get(name)
        return f'<div class="pb" data-slot="{pb}"></div>' if pb else ""
    return (f'<div class="ad" style="margin-block:12px"><ins class="adsbygoogle" style="display:block" data-ad-client="{ADSENSE_CLIENT}" '
            f'data-ad-slot="{slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
            '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script></div>')

def ads_in(html_text):
    return re.sub(r"<!--AD:(\w+)-->", lambda m: ad(m.group(1)), html_text)

def reviews_html(p, rv):
    stars = lambda n: "★" * n + "☆" * (5 - n)
    items = "".join(f'<li style="padding:12px 0;border-top:1px solid var(--line)"><div style="color:var(--accent);letter-spacing:2px" aria-label="{r["stars"]} out of 5">{stars(r["stars"])}</div>'
                    f'<p style="margin:4px 0">{e(r["text"])}</p><small style="color:var(--muted)">{e(r["name"])} · {e(r["date"])}</small></li>' for r in rv)
    avg = (f'<p class="sub" style="margin:0"><strong style="color:var(--ink)">{p["rating"]} out of 5</strong> from {len(rv)} {"review" if len(rv) == 1 else "reviews"}, best first</p>'
           if rv else '<p class="sub" style="margin:0">No reviews yet. Be the first to share what you think.</p>')
    return (f'<section class="card" id="reviews" style="margin-top:16px"><h2 style="margin:0">Reviews</h2>{avg}'
            f'<ul style="list-style:none;margin:0;padding:0">{items}</ul>'
            f'<a href="{FORM}{e(p["id"])}" target="_blank" rel="noopener" style="justify-self:start;min-height:44px;display:inline-flex;align-items:center;padding:0 18px;border-radius:999px;background:var(--accent);color:var(--accent-ink);text-decoration:none;font-weight:600">Write a review</a></section>')

def compact(data):
    """Small products.json for the home page: each store link that is just the store's search for
    "brand name" is stored as an index into a shared store table; the browser rebuilds the URL.
    Offers with a price or a custom link keep them. Keeps the file small with 10,000+ products."""
    import urllib.parse
    stores, idx, out = [], {}, []
    for p in data["products"]:
        dl = {}
        for rg, offers in (p.get("offers") or {}).items():
            pr = [o for o in offers if o.get("price") is not None]
            d = (min(pr, key=lambda o: o["price"]).get("deal") or {}) if pr else {}
            if d.get("fake"): dl[rg] = "fake"
            elif d.get("low90"): dl[rg] = "low90"
            elif d.get("drop"): dl[rg] = f'drop:{d["drop"]}'
        if dl:
            p = {**p, "dl": dl}
        q = urllib.parse.quote_plus(f'{p["brand"]} {p["name"]}')
        o2 = {}
        for rg, offers in (p.get("offers") or {}).items():
            lst = []
            for o in offers:
                url = o.get("url") or ""
                tpl = url.replace(q, "{q}", 1) if q in url else None
                key = (rg, o["source"], tpl)
                if tpl:
                    if key not in idx:
                        idx[key] = len(stores); stores.append([o["source"], tpl])
                    lst.append(idx[key] if o.get("price") is None else [idx[key], o["price"]])
                else:
                    lst.append({k: v for k, v in o.items() if v is not None and k in ("source", "price", "url")})
            if lst:
                o2[rg] = lst
        q2 = {k: v for k, v in p.items() if k not in ("offers", "wait") and v not in (None, "", [])}
        q2["o"] = o2
        out.append(q2)
    d = {k: v for k, v in data.items() if k != "products"}
    d["stores"] = stores; d["products"] = out
    return d

def main():
    tpl = open("src/index.html", encoding="utf-8").read()
    style = re.search(r"<style>.*?</style>", tpl, re.S).group(0)
    fonts = re.search(r'<link rel="stylesheet"[^>]+>', tpl).group(0)
    body = tpl[tpl.index('<div id="app">'):]
    data = json.load(open("data/products.json", encoding="utf-8"))
    # Emad 2026-12-10: Middle East regions paused (US, Canada, UK, Europe only). Their offers stay in
    # data/; set PAUSED_REGIONS="" to bring them back.
    for p in data["products"]:
        for rg in PAUSED:
            (p.get("offers") or {}).pop(rg, None)
    prods = data["products"]
    # Openly licensed photos (Open Beauty Facts, CC BY-SA) found by scripts/find_photos.py
    # Open Beauty Facts photos: off 2026-12-06, back ON 2026-12-10 (Emad). Store photos (eBay/Awin) win; set USE_OBF_PHOTOS=0 to switch off.
    photos = (json.load(open("data/photos.json", encoding="utf-8")) if os.path.exists("data/photos.json") and os.environ.get("USE_OBF_PHOTOS", "1") == "1" else {})
    for p in prods:
        if not p.get("image") and p["id"] in photos:
            p["image"] = photos[p["id"]]["image"]; p["image_credit"] = photos[p["id"]]["source"]
            if re.search(r"\.400\.jpg$", p["image"]):  # Open Beauty Facts: 400px for cards, full size for sharp screens
                p["image_large"] = re.sub(r"\.400\.jpg$", ".full.jpg", p["image"])
    # Paid placements from data/sponsored.csv (brand or single product, between start and end dates). Always labelled.
    today_s = date.today().isoformat()
    spons = []
    if os.path.exists("data/sponsored.csv"):
        import csv
        for r in csv.DictReader(open("data/sponsored.csv", encoding="utf-8-sig")):
            if (r.get("start") or "0") <= today_s <= (r.get("end") or "9"):
                spons.append(r)
    for p in prods:
        for r in spons:
            if (r.get("product_id") or "").strip() == p["id"] or (r.get("brand") or "").strip().lower() == p["brand"].lower() and not (r.get("product_id") or "").strip():
                p["sponsored"] = (r.get("label") or "").strip() or "Sponsored"
                break
    for p in prods:
        p["sub"] = sub_for(p)
        p["cols"] = collections_for(p)
    data["subs"] = sub_order()
    # Brand logos: each brand's own site icon via Google's public favicon service (brand -> domain in data/brand_domains.json).
    doms = json.load(open("data/brand_domains.json", encoding="utf-8")) if os.path.exists("data/brand_domains.json") else {}
    data["logos"] = {b: f"https://www.google.com/s2/favicons?domain={d}&sz=128" for b, d in doms.items()}
    data["logos"]["Celixi"] = "/brand-celixi.png"  # Emad's own logo file (static/)
    reviews = json.load(open("data/reviews.json", encoding="utf-8")) if os.path.exists("data/reviews.json") else {}
    for p in prods:
        rv = reviews.get(p["id"]) or []
        if rv:
            p["rating"] = round(sum(r["stars"] for r in rv) / len(rv), 1); p["reviews"] = len(rv)
    shutil.rmtree("dist", ignore_errors=True)
    os.makedirs("dist/p"); os.makedirs("dist/data")
    json.dump(compact(data), open("dist/data/products.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    extra_urls = []
    # Favicon and app icons (static/) go to the site root.
    for f in os.listdir("static"):
        shutil.copy(os.path.join("static", f), os.path.join("dist", f))

    # Home page (product links for crawlers live on all-products.html).
    body_out = ads_in(body)
    body_out = body_out.replace('<script>', '<script>window.BUTYFY_ADS=' + json.dumps({"client": ADSENSE_CLIENT, "feed": (ADS.get("feed") or ADS.get("default") or "").strip()}) + ';</script>\n<script>', 1)
    org = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": SITE + "/#website", "name": "Butyfy", "url": SITE + "/", "publisher": {"@id": SITE + "/#org"},
         "inLanguage": ["en"] + list(I18N)},
        {"@type": "Organization", "@id": SITE + "/#org", "name": "Butyfy", "url": SITE + "/", "logo": SITE + "/icon-512.png",
         "description": "Butyfy compares beauty product prices across online stores so shoppers find the best price.",
         "sameAs": ["https://www.pinterest.com/butyfyeg/"]}]}
    ld = f'<script type="application/ld+json">{json.dumps(org)}</script>\n'
    desc = "Compare beauty prices across Amazon, Walmart, eBay, Sephora, Ulta, Boots, Douglas and more. Find the lowest price on skincare, makeup, hair and fragrance."
    with open("dist/index.html", "w", encoding="utf-8") as f:
        f.write(head("Butyfy: compare beauty prices across every store", desc, "/", fonts + "\n" + style + "\n" + ld, alts="/")
                + "</head>\n<body>\n" + body_out.replace("<!--LANGS-->", langs_html("en", "/")) + "\n</body>\n</html>\n")
    for lang, L in I18N.items():
        cut = body_out.index("<script>")
        static, script = body_out[:cut], body_out[cut:]
        static = tr_html(lang, static.replace("We help you find your products at the best price across all platforms.", L["_meta"]["footer_aff"]))
        static = static.replace("<!--LANGS-->", langs_html(lang, "/"))
        script = script.replace("<script>", "<script>window.BUTYFY_I18N=" + json.dumps(L["ui"], ensure_ascii=False) + ";</script>\n<script>", 1)
        os.makedirs(f"dist/{lang}", exist_ok=True)
        with open(f"dist/{lang}/index.html", "w", encoding="utf-8") as f:
            f.write(head(L["_meta"]["title"], L["_meta"]["desc"], f"/{lang}/", fonts + "\n" + style + "\n" + ld, lang=lang, alts="/")
                    + "</head>\n<body>\n" + static + script + "\n</body>\n</html>\n")
        extra_urls.append(f"{SITE}/{lang}/")

    STORE_RANK = ["Celixi", "Amazon", "Amazon.ae", "Amazon.sa", "Amazon.eg", "eBay", "Walmart", "Walmart.ca", "Target", "Sephora", "Ulta", "Lookfantastic", "Cult Beauty",
                  "Boots", "Superdrug", "Notino", "Douglas", "Flaconi", "bol", "noon", "Jumia", "Miswag", "iHerb"]
    store_rank = lambda s: STORE_RANK.index(s) if s in STORE_RANK else 99
    # Related products (Emad 2026-12-10): other sizes of the same product, then 10 competitors
    # (same type, other brands, best sellers first, one per brand), then more from the same brand.
    SIZE_STRIP = re.compile(r"[,(\-–]?\s*\d+(?:[.,]\d+)?\s*(?:fl\.?\s*oz|oz|ml|g|gr|grams?|l|ct|count|pack|pcs)\b\.?\)?", re.I)
    def base_name(n):
        return re.sub(r"\s+", " ", SIZE_STRIP.sub(" ", n.lower())).strip(" ,-–")
    rank_key = lambda q: (q.get("rank") or 9999, q["name"])
    by_id = {q["id"]: q for q in prods}
    groups, by_type, by_brand = {}, {}, {}
    for q in sorted(prods, key=rank_key):
        groups.setdefault((q["brand"].lower(), base_name(q["name"])), []).append(q)
        by_type.setdefault((q["cat"], q.get("sub") or ""), []).append(q)
        by_brand.setdefault(q["brand"].lower(), []).append(q)
    def low_price(q):
        pr = [o["price"] for o in q["offers"].get("US", []) if o.get("price") is not None]
        return f'<span style="color:var(--best);font-weight:700">{money(min(pr), "US")}</span>' if pr else '<span style="color:var(--muted)">See prices</span>'
    def mini(q):
        pic = (f'<img src="{e(q["image"])}" alt="" loading="lazy" style="width:100%;height:100%;object-fit:cover">' if q.get("image")
               else f'<span style="font:800 32px var(--font-display);color:var(--accent)">{e(q["brand"][:1].upper())}</span>')
        return (f'<a href="{e(q["id"])}.html" style="display:grid;gap:4px;text-decoration:none;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:8px">'
                f'<span style="aspect-ratio:1;border-radius:8px;background:#fff;display:flex;align-items:center;justify-content:center;overflow:hidden">{pic}</span>'
                f'<span style="font-size:12px;color:var(--muted)">{e(q["brand"])}</span><span style="font-size:13px;font-weight:600;line-height:1.25">{e(sizes(q["name"]))}</span>{low_price(q)}'
                + (f'<span style="font-size:11px;color:var(--muted)">{unit_price(min(o["price"] for o in q["offers"]["US"] if o.get("price") is not None), q["size"], "US")}</span>' if unit_of(q) else "") + '</a>')
    def unit_of(q):
        pr = [o["price"] for o in q["offers"].get("US", []) if o.get("price") is not None]
        return min(pr) / q["size"]["v"] if pr and q.get("size") else None
    def dupes_html(p):
        """Smart alternatives: other brands with similar key ingredients (data/dupes.json), cheapest first."""
        items = []
        for d in DUPES.get(p["id"], []):
            q = by_id.get(d["id"])
            if q:
                items.append((q, d))
        if not items:
            return ""
        mine = [o["price"] for o in p["offers"].get("US", []) if o.get("price") is not None]
        mu = unit_of(p)
        cards = []
        for q, d in items:
            qp = [o["price"] for o in q["offers"].get("US", []) if o.get("price") is not None]
            qu = unit_of(q)
            save = ""
            if mu and qu and qu < mu * 0.95 and p["size"]["u"] == q["size"]["u"]:
                save = f'{round((1 - qu / mu) * 100)}% cheaper per {"fl oz" if q["size"]["u"] == "ml" else "oz"}'
            elif mine and qp and min(qp) < min(mine) * 0.95:
                save = f'{round((1 - min(qp) / min(mine)) * 100)}% cheaper'
            cards.append((0 if save else 1, q, d, save))
        cards.sort(key=lambda c: (c[0], -c[2]["score"]))
        shared = ", ".join(items[0][1]["shared"][:4])
        def card(q, d, save):
            pic = (f'<img src="{e(q["image"])}" alt="" loading="lazy" style="width:100%;height:100%;object-fit:cover">' if q.get("image")
                   else f'<span style="font:800 32px var(--font-display);color:var(--accent)">{e(q["brand"][:1].upper())}</span>')
            return (f'<a href="{e(q["id"])}.html" style="display:grid;gap:4px;text-decoration:none;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:8px">'
                    f'<span style="aspect-ratio:1;border-radius:8px;background:#fff;display:flex;align-items:center;justify-content:center;overflow:hidden">{pic}</span>'
                    f'<span style="font-size:12px;color:var(--muted)">{e(q["brand"])}</span><span style="font-size:13px;font-weight:600;line-height:1.25">{e(sizes(q["name"]))}</span>'
                    + (f'<span class="flag">{save}</span>' if save else "") + low_price(q)
                    + f'<span style="font-size:11px;color:var(--muted)">Shares: {e(", ".join(d["shared"][:3]))}</span></a>')
        return (f'<section style="margin-top:28px" id="dupes"><h2 class="display" style="font-size:22px;margin:0 0 4px">Smart alternatives: similar key ingredients</h2>'
                f'<p class="sub" style="margin:0 0 12px;font-size:13px">Other brands whose ingredient lists share the key ingredients of this one (like {e(shared)}). '
                'Matched from published ingredient lists: the same ingredients don&rsquo;t always mean the same amounts or results.</p>'
                f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px">{"".join(card(q, d, sv) for _, q, d, sv in cards)}</div></section>')
    def strip_html(title, items):
        if not items:
            return ""
        return (f'<section style="margin-top:28px"><h2 class="display" style="font-size:22px;margin:0 0 12px">{e(title)}</h2>'
                f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px">{"".join(mini(q) for q in items)}</div></section>')
    def related(p, shown=frozenset()):
        same = [q for q in groups.get((p["brand"].lower(), base_name(p["name"])), []) if q["id"] != p["id"]][:8]
        seen, comp = {p["brand"].lower()}, []
        for q in by_type.get((p["cat"], p.get("sub") or ""), []) + by_type.get((p["cat"], ""), []):
            if q["brand"].lower() not in seen and q["id"] not in shown:
                seen.add(q["brand"].lower()); comp.append(q)
            if len(comp) >= 10:
                break
        if len(comp) < 10:  # fill from the whole category
            for q in sorted((x for x in prods if x["cat"] == p["cat"]), key=rank_key):
                if q["brand"].lower() not in seen:
                    seen.add(q["brand"].lower()); comp.append(q)
                if len(comp) >= 10:
                    break
        skip = {q["id"] for q in same} | {p["id"]}
        brand = [q for q in by_brand.get(p["brand"].lower(), []) if q["id"] not in skip][:10]
        return (dupes_html(p) + strip_html("Other sizes", same) + strip_html(f"More similar {(p.get('sub') or CATS.get(p['cat'], 'beauty')).lower()}", comp),
                strip_html(f"More from {p['brand']}", brand))
    # Product details, side-by-side comparison and FAQ (Emad 2026-12-11), from allowed data only (see scripts/product_info.py).
    DET = json.load(open("data/obf-details.json", encoding="utf-8")) if os.path.exists("data/obf-details.json") else {}
    INFO = {q["id"]: PI.info(q, DET) for q in prods}
    BOX = 'style="margin-top:28px;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px 18px"'
    H2 = 'class="display" style="font-size:22px;margin:0 0 10px"'
    def lows(q):
        """Lowest price per region: {rg: (price, unit_value or None)}."""
        out = {}
        for rg in REGIONS:
            pr = [o["price"] for o in q["offers"].get(rg, []) if o.get("price") is not None]
            if pr:
                out[rg] = (min(pr), min(pr) / q["size"]["v"] if q.get("size") else None)
        return out
    def details_html(p, inf, size_s):
        rows = [("Brand", f'<a href="../?brand={urllib.parse.quote(p["brand"])}">{e(p["brand"])}</a>'),
                ("Type", e(inf["type"][:1].upper() + inf["type"][1:])), ("Category", f'{e(CATS.get(p["cat"], "Beauty"))} › {e(p.get("sub") or "Other")}')]
        if size_s:
            rows.append(("Size", e(size_s)))
        if inf["spf"]:
            rows.append(("Sun protection", f'SPF {e(inf["spf"])}'))
        if inf["needs"]:
            rows.append(("Made for", e(", ".join(inf["needs"]))))
        if inf["actives"]:
            rows.append(("Key ingredients", e(", ".join(inf["actives"][:6]))))
        if inf["fragrance"] is not None:
            rows.append(("Fragrance", "Listed in the ingredients" if inf["fragrance"] else "None listed in the ingredients"))
        dl = "".join(f'<div style="display:grid;grid-template-columns:140px 1fr;gap:10px;padding:7px 0;border-top:1px solid var(--line)"><dt style="color:var(--muted);font-size:14px">{k}</dt><dd style="margin:0;font-size:14px">{v}</dd></div>' for k, v in rows)
        out = (f'<section {BOX} id="details"><h2 {H2}>Product details</h2>'
               f'<p style="margin:0 0 12px;line-height:1.55">{e(PI.about(p, inf, size_s, CATS.get(p["cat"], "Beauty")))}</p><dl style="margin:0">{dl}</dl></section>')
        notes = [(a, PI.NOTES[a]) for a in inf["actives"] if a in PI.NOTES][:6]
        if notes:
            out += (f'<section {BOX} id="ingredients"><h2 {H2}>Key ingredients explained</h2><ul style="margin:0;padding-left:20px;line-height:1.55">'
                    + "".join(f'<li><strong>{e(a[:1].upper() + a[1:])}</strong>: {e(n)}.</li>' for a, n in notes)
                    + '</ul><p class="sub" style="font-size:12px;margin:10px 0 0">General notes on what these ingredients are commonly used for, not claims about this product. '
                    'An ingredient list shows what is in a product, not how much.</p></section>')
        if inf["how"]:
            out += (f'<section {BOX} id="how-to-use"><h2 {H2}>How to use</h2><ol style="margin:0;padding-left:20px;line-height:1.55">'
                    + "".join(f"<li>{e(t)}</li>" for t in inf["how"])
                    + f'</ol><p class="sub" style="font-size:12px;margin:10px 0 0">General tips for this type of product. Always follow the directions and warnings on the {e(p["brand"])} pack, and patch test new skincare.</p></section>')
        if inf["ings"]:
            out += (f'<details {BOX.replace("margin-top:28px", "margin-top:16px")}><summary style="cursor:pointer;font-weight:600">Full ingredient list ({len(inf["ings"])})</summary>'
                    f'<p style="margin:10px 0 0;font-size:14px;line-height:1.6">{e(", ".join(PI.pretty_ing(i) for i in inf["ings"]))}</p>'
                    f'<p class="sub" style="font-size:12px;margin:8px 0 0">Source: <a href="https://world.openbeautyfacts.org/" rel="nofollow">Open Beauty Facts</a> (ODbL). Formulas change: check the pack before you buy if you avoid an ingredient.</p></details>')
        return out
    def compare_html(p):
        """This product next to up to 5 similar ones (same type, other brands, one each): size, lowest price and price per unit per region."""
        inf, seen, cands = INFO[p["id"]], {p["brand"].lower()}, []
        pool = by_type.get((p["cat"], p.get("sub") or ""), [])
        for q in pool:
            if q["brand"].lower() in seen:
                continue
            qi = INFO[q["id"]]
            sc = 3 * len(set(qi["actives"]) & set(inf["actives"])) + 2 * len(set(qi["needs"]) & set(inf["needs"])) + (2 if lows(q) else 0) + (1 if q.get("size") else 0) + (1 if q.get("image") else 0)
            cands.append((-sc, rank_key(q), q))
            seen.add(q["brand"].lower())
        cands.sort(key=lambda c: (c[0], c[1]))
        rows = [p] + [c[2] for c in cands[:5]]
        if len(rows) < 3:
            return "", set()
        L = {q["id"]: lows(q) for q in rows}
        best = {}  # region -> id with the lowest price per unit (same unit as this product)
        for rg in REGIONS:
            vals = [(L[q["id"]][rg][1], q["id"]) for q in rows if rg in L[q["id"]] and L[q["id"]][rg][1] and (not p.get("size") or q["size"]["u"] == p["size"]["u"])]
            if len(vals) > 1:
                best[rg] = min(vals)[1]
        def cell(q, kind):
            spans, has = [], set()
            for rg, (pr, per) in L[q["id"]].items():
                if kind == "price":
                    has.add(rg); spans.append((rg, f'font-weight:700;color:var(--best)', money(pr, rg)))
                elif per:
                    has.add(rg); spans.append((rg, "", unit_price(pr, q["size"], rg) + (' <span class="flag">Best value</span>' if best.get(rg) == q["id"] else "")))
            spans.append(("-", "color:var(--muted)", "See prices" if kind == "price" else "–"))
            show = "US" if "US" in has else "-"  # before the region script runs (and without JS): US
            return "".join(f'<span data-r="{rg}" style="{st}{"" if rg == show else ";display:none"}">{txt}</span>' for rg, st, txt in spans)
        td = 'style="padding:9px 8px;border-top:1px solid var(--line);vertical-align:top"'
        body = ""
        for q in rows:
            qi, me = INFO[q["id"]], q["id"] == p["id"]
            name = (f'<strong>{e(q["brand"])}</strong><br>' + (f'{e(sizes(q["name"]))} <span class="flag">This product</span>' if me else f'<a href="{e(q["id"])}.html">{e(sizes(q["name"]))}</a>'))
            notes = ", ".join((qi["needs"][:2] + qi["actives"][:3])) or "–"
            hl = ' style="background:var(--tint)"' if me else ""
            body += (f'<tr{hl}><td {td}>{name}</td><td {td}>{e(PI.size_text(q.get("size")) or "–")}</td>'
                     f'<td {td} class="rp">{cell(q, "price")}</td><td {td} class="rp">{cell(q, "unit")}</td><td {td}>{e(notes)}</td></tr>')
        th = 'style="text-align:left;padding:8px;font-size:12px;color:var(--muted);font-weight:600;white-space:nowrap"'
        sub = (p.get("sub") or CATS.get(p["cat"], "beauty")).lower()
        html_ = (f'<section style="margin-top:28px" id="compare"><h2 {H2.replace("0 0 10px", "0 0 4px")}>Compare side by side: similar {e(sub)}</h2>'
                 f'<p class="sub" style="margin:0 0 12px;font-size:13px">Same type of product from other brands, picked for shared key ingredients and skin or hair needs. Lowest price we found today in your region; per-unit price shows the better deal when sizes differ.</p>'
                 f'<div style="overflow-x:auto;background:var(--surface);border:1px solid var(--line);border-radius:14px"><table class="cmp" style="width:100%;border-collapse:collapse;font-size:14px;min-width:620px">'
                 f'<thead><tr><th {th}>Product</th><th {th}>Size</th><th {th}>Lowest price</th><th {th}>Price per unit</th><th {th}>Made for / key ingredients</th></tr></thead><tbody>{body}</tbody></table></div></section>')
        return html_, {q["id"] for q in rows}
    def faq(p, inf, size_s):
        qa = []
        us = lows(p).get("US")
        stores = []
        for rg in ("US", "UK", "CA", "DE", "FR"):
            for o in p["offers"].get(rg, []):
                if o["source"] not in stores:
                    stores.append(o["source"])
        if us:
            qa.append((f'What is the lowest price for {p["brand"]} {p["name"]}?', f'The lowest US price we found today is {money(us[0], "US")}. Prices change often, so check the store before you buy. Butyfy shows prices for your own country on this page.'))
        if stores:
            qa.append((f'Where can I buy {p["brand"]} {p["name"]}?', f'Butyfy compares it at {", ".join(stores[:6])}. Pick your country on the page to see the stores that ship to you.'))
        if size_s:
            qa.append((f'What size is {p["brand"]} {p["name"]}?', f'It is {size_s}. When sizes differ, compare the price per unit to find the better deal.'))
        if inf["actives"]:
            qa.append((f'What are the key ingredients in {p["brand"]} {p["name"]}?', f'Its ingredient list includes {", ".join(inf["actives"][:5])}. See the full ingredient list on this page.'))
        if inf["needs"]:
            qa.append((f'Who is {p["brand"]} {p["name"]} for?', f'{p["brand"]} names it for {", ".join(inf["needs"])}.'))
        if len(qa) < 2:
            return "", None
        html_ = (f'<section {BOX} id="faq"><h2 {H2}>Questions</h2>'
                 + "".join(f'<details style="border-top:1px solid var(--line);padding:9px 0"><summary style="cursor:pointer;font-weight:600">{e(q)}</summary><p style="margin:8px 0 0;line-height:1.55">{e(a)}</p></details>' for q, a in qa)
                 + "</section>")
        ld_ = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
        return html_, ld_
    # One page per product, prices for every region as plain HTML tables plus Product schema.
    for p in prods:
        sections, offers_ld = [], []
        for rg, (rname, cur, _) in REGIONS.items():
            offs = sorted(p["offers"].get(rg, []), key=lambda o: (o.get("price") is None, o.get("price") or 0, store_rank(o["source"])))[:5]  # Emad: 5 cheapest only
            if not offs:
                continue
            priced = [o for o in offs if o.get("price") is not None]
            rows = "".join(f'<li><div><span>{e(o["source"])}</span>{"<span class=best>Lowest</span>" if i == 0 and len(priced) > 1 else ""}'
                           + (f'<span class="sig">{unit_price(o["price"], p.get("size"), rg)}</span>' if o.get("price") is not None and p.get("size") else "")
                           + deal_flag(o, rg) + trust_note(o) + door_price(o, rg) + '</div>'
                           f'<div style="display:flex;align-items:center;gap:10px">'
                           + (f'<span class="price">{money(o["price"], rg)}</span>' if o.get("price") is not None else "")
                           + f'<a href="{e(o["url"])}" rel="sponsored noopener" target="_blank">{"Shop" if o.get("price") is not None else "See price"}</a></div></li>' for i, o in enumerate(offs))
            summary = (f'<p class="from"><strong>{money(priced[0]["price"], rg)}</strong><span>{"lowest of " + str(len(priced)) + " stores, at " if len(priced) > 1 else "at "}{e(priced[0]["source"])}</span></p>'
                       if priced else f'<p class="from"><span>See today’s price at {len(offs)} {"store" if len(offs) == 1 else "stores"}</span></p>')
            sections.append(f'<section class="card" data-region="{rg}"><h2>Where to buy in {rname}</h2>{summary}{wait_html((p.get("wait") or {}).get(rg))}'
                            f'<ul class="offers">{rows}</ul></section>')
            if priced:
                offers_ld.append({"@type": "AggregateOffer", "priceCurrency": cur, "lowPrice": priced[0]["price"],
                                  "highPrice": priced[-1]["price"], "offerCount": len(priced), "areaServed": rname})
        cat = CATS.get(p["cat"], "Beauty")
        inf, size_s = INFO[p["id"]], PI.size_text(p.get("size"))
        cmp_html, shown = compare_html(p)
        rel_html, brand_html = related(p, shown)
        faq_html, faq_ld = faq(p, inf, size_s)
        ld = {"@context": "https://schema.org", "@type": "Product", "name": p["name"], "brand": {"@type": "Brand", "name": p["brand"]},
              "category": cat, "url": f'{SITE}/p/{p["id"]}.html', "description": PI.about(p, inf, size_s, cat)}
        if size_s:
            ld["size"] = size_s
        if offers_ld:
            ld["offers"] = offers_ld
        prv = (reviews.get(p["id"]) or [])[:5]
        if p.get("reviews") and prv:
            ld["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": p["rating"], "reviewCount": p["reviews"]}
            ld["review"] = [{"@type": "Review", "reviewRating": {"@type": "Rating", "ratingValue": r["stars"]}, "author": {"@type": "Person", "name": r["name"]},
                             "reviewBody": r["text"]} for r in prv]
        if p.get("image"):
            ld["image"] = p.get("image_large") or p["image"]
        if "offers" not in ld and "review" not in ld:
            # Google needs offers, review or aggregateRating on a Product. Without a price or reviews yet,
            # publish a breadcrumb instead of an incomplete Product (fixes the Search Console warning).
            ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Butyfy", "item": f"{SITE}/"},
                {"@type": "ListItem", "position": 2, "name": cat, "item": f"{SITE}/all-products.html"},
                {"@type": "ListItem", "position": 3, "name": f'{p["brand"]} {p["name"]}'}]}
        else:
            # Priced or reviewed pages get the breadcrumb too, next to the Product (rich result trail in Google).
            ld = {"@context": "https://schema.org", "@graph": [{k: v for k, v in ld.items() if k != "@context"}, {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Butyfy", "item": f"{SITE}/"},
                {"@type": "ListItem", "position": 2, "name": cat, "item": f"{SITE}/all-products.html"},
                {"@type": "ListItem", "position": 3, "name": f'{p["brand"]} {p["name"]}'}]}]}
        if faq_ld:  # FAQ next to the Product / breadcrumb, in one @graph
            ld = {"@context": "https://schema.org", "@graph": (ld["@graph"] if "@graph" in ld else [{k: v for k, v in ld.items() if k != "@context"}]) + [faq_ld]}
        us = sorted([o for o in p["offers"].get("US", []) if o.get("price") is not None], key=lambda o: o["price"])
        stores = sorted({o["source"] for v in p["offers"].values() for o in v})
        d = f'{p["name"]} by {p["brand"]}: compare prices at {", ".join(stores[:4]) or "top stores"}.' + (f' Lowest today {money(us[0]["price"], "US")}.' if us else "")
        d += (f' Size {size_s}.' if size_s else "") + (f' Key ingredients: {", ".join(inf["actives"][:3])}.' if inf["actives"] else "")
        page = (head(f'{p["brand"]} {p["name"]} price comparison | Butyfy', d, f'/p/{p["id"]}.html',
                     fonts + "\n" + style + f'\n<script type="application/ld+json">{json.dumps(ld)}</script>\n')
                + f'''</head>
<body>
{tr_html("en", TOPBAR)}
<header><div class="wrap"><a class="logo display" href="../"><i aria-hidden="true"></i>Butyfy</a>{nav("en", "/", ["en"])}</div></header>
<main class="wrap block" style="padding-top:28px;max-width:860px">
<p class="brand"><a href="../" style="color:inherit">Home</a> › <a href="../?cat={p["cat"]}" style="color:inherit">{e(cat)}</a> › <a href="../?cat={p["cat"]}&amp;sub={urllib.parse.quote(p["sub"])}" style="color:inherit">{e(p["sub"])}</a> · <a href="../?brand={urllib.parse.quote(p["brand"])}" style="color:inherit">More from {e(p["brand"])}</a></p>
{f'<p style="margin:0"><span style="display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 8px;border-radius:6px;background:var(--tint);color:var(--accent)">{e(p["sponsored"])}</span></p>' if p.get("sponsored") else ""}
<h1 class="display" style="font-size:clamp(28px,4vw,44px)">{e(p["brand"])} {e(sizes(p["name"]))}</h1>
<p class="sub">{e(p["brand"])} · {e(cat)}. Stores set their own prices, which can change.</p>
{f'<div style="max-width:360px;aspect-ratio:1;border-radius:16px;background:#fff;border:1px solid var(--line);margin:8px 0 4px;padding:12px;box-sizing:border-box"><img src="{e(p.get("image_large") or p["image"])}" alt="{e(p["brand"])} {e(p["name"])}" width="336" height="336" style="width:100%;height:100%;object-fit:contain;display:block" fetchpriority="high"></div>' + (f'<p class="sub" style="font-size:12px;margin:0 0 16px">Photo: <a href="{e(p["image_credit"])}" rel="nofollow">Open Beauty Facts</a>, <a href="https://creativecommons.org/licenses/by-sa/3.0/" rel="license nofollow">CC BY-SA 3.0</a></p>' if p.get("image_credit") else '<div style="height:12px"></div>') if p.get("image") else ""}
{ad("product")}
<div id="regions" style="display:grid;gap:16px">{"".join(sections)}</div>
{details_html(p, inf, size_s)}
{cmp_html}
{rel_html}
{reviews_html(p, reviews.get(p["id"]) or [])}
{faq_html}
{brand_html}

</main>
<footer><div class="wrap">{FOOTNAV}<span>We help you find your products at the best price across all platforms.</span><span>© 2026 Butyfy · butyfy.com</span></div></footer>
<script>
(function(){{var tz="";try{{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||""}}catch(e){{}}
var CA=/^America\\/(Toronto|Vancouver|Edmonton|Winnipeg|Halifax|St_Johns|Regina|Montreal|Moncton|Glace_Bay|Goose_Bay|Whitehorse|Yellowknife|Iqaluit|Dawson_Creek|Fort_Nelson|Swift_Current|Rankin_Inlet|Resolute|Cambridge_Bay|Inuvik|Atikokan|Creston|Dawson)$/.test(tz);var ME={{}};var EUC={{"Europe/Berlin":"DE","Europe/Busingen":"DE","Europe/Paris":"FR","Europe/Madrid":"ES","Atlantic/Canary":"ES","Africa/Ceuta":"ES","Europe/Rome":"IT","Europe/Amsterdam":"NL","Europe/Dublin":"IE"}};var r=ME[tz]||EUC[tz]||(tz==="Europe/London"?"UK":tz.indexOf("Europe/")===0?"EU":CA?"CA":"US");try{{r=localStorage.getItem("butyfy-region")||r}}catch(e){{}}
var box=document.getElementById("regions"),s=box.querySelector('[data-region="'+r+'"]')||box.querySelector('[data-region="US"]')||box.firstElementChild;if(s){{[].forEach.call(box.children,function(x){{if(x!==s)x.style.display="none"}});}}
var rr=s?s.getAttribute("data-region"):r;[].forEach.call(document.querySelectorAll(".rp"),function(c){{var k=c.querySelector('[data-r="'+rr+'"]')?rr:"-";[].forEach.call(c.querySelectorAll("[data-r]"),function(x){{if(x.parentNode===c)x.style.display=x.getAttribute("data-r")===k?"":"none"}})}});}})();
</script>
</body>
</html>
''')
        with open(f'dist/p/{p["id"]}.html', "w", encoding="utf-8") as f:
            f.write(page)


    # Simple text pages (about, privacy, contact) from pages/*.md: "title:", "description:", "---", then HTML body.
    page_langs = {}  # slug -> languages it exists in
    guide_index = []
    for lang in ["en"] + list(I18N):
        d = "pages" if lang == "en" else f"pages/{lang}"
        for fn in os.listdir(d) if os.path.isdir(d) else []:
            if fn.endswith(".md"):
                page_langs.setdefault(fn[:-3], []).append(lang)
    for lang, fn in [(l, f) for l in ["en"] + list(I18N) for f in sorted(os.listdir("pages" if l == "en" else f"pages/{l}")) if os.path.isdir("pages" if l == "en" else f"pages/{l}")]:
        if not fn.endswith(".md"):
            continue
        raw = open(os.path.join("pages" if lang == "en" else f"pages/{lang}", fn), encoding="utf-8").read()
        meta, body_html = raw.split("\n---\n", 1)
        kv = dict(line.split(":", 1) for line in meta.strip().splitlines())
        title, desc = kv["title"].strip(), kv["description"].strip()
        slug = fn[:-3]
        faq = [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
               for q, a in re.findall(r"<summary>(.*?)</summary><p>(.*?)</p>", body_html)]
        faq_ld = (f'<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faq})}</script>\n'
                  if faq else "")
        if slug.startswith("guide-"):
            src = os.path.join("pages" if lang == "en" else f"pages/{lang}", fn)
            mod = date.fromtimestamp(os.path.getmtime(src)).isoformat()
            url = SITE + lpath(lang, f"/{slug}.html")
            art = {"@context": "https://schema.org", "@graph": [
                {"@type": "Article", "headline": title, "description": desc, "inLanguage": lang, "url": url,
                 "mainEntityOfPage": url, "dateModified": mod, "author": {"@type": "Organization", "name": "Butyfy", "url": SITE + "/"},
                 "publisher": {"@type": "Organization", "name": "Butyfy", "logo": {"@type": "ImageObject", "url": SITE + "/icon-512.png"}},
                 **({"image": f"{SITE}/pin-{slug}.jpg"} if os.path.exists(f"static/pin-{slug}.jpg") else {})},
                {"@type": "BreadcrumbList", "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Butyfy", "item": SITE + lpath(lang, "/")},
                    {"@type": "ListItem", "position": 2, "name": "Guides", "item": SITE + lpath(lang, "/guides.html")},
                    {"@type": "ListItem", "position": 3, "name": title, "item": url}]}]}
            faq_ld += f'<script type="application/ld+json">{json.dumps(art, ensure_ascii=False)}</script>\n'
            guide_index.append((lang, slug, title, desc))
        avail = page_langs[slug]
        if lang != "en":  # links to product pages and untranslated pages go to the English site
            body_html = body_html.replace('href="p/', 'href="/p/')
            body_html = re.sub(r'href="([a-z0-9-]+)\.html"', lambda m: m.group(0) if lang in page_langs.get(m.group(1), []) else f'href="/{m.group(1)}.html"', body_html)
        with open(f"dist/{lpath(lang, '/' + slug + '.html')[1:]}", "w", encoding="utf-8") as f:
            f.write(head(f"{title} | Butyfy", desc, lpath(lang, f"/{slug}.html"), (f'<meta property="og:image" content="{SITE}/pin-{slug}.jpg">\n' if os.path.exists(f"static/pin-{slug}.jpg") else "") + fonts + "\n" + style + "\n" + faq_ld, lang=lang, alts=f"/{slug}.html" if len(avail) > 1 else None)
                    + f'''</head>
<body>
{tr_html(lang, TOPBAR)}
<header><div class="wrap"><a class="logo display" href="./"><i aria-hidden="true"></i>Butyfy</a>{nav(lang, f"/{slug}.html", avail)}</div></header>
<main class="wrap block" style="padding-top:28px;max-width:{1100 if slug == "guides" else 760}px">
<h1 class="display" style="font-size:clamp(28px,4vw,44px)">{e(title)}</h1>
{ads_in(body_html)}
{pin_img(slug, title) if lang == "en" else ""}
{ad("bottom")}
</main>
<footer><div class="wrap">{footnav(lang)}<span>© 2026 Butyfy · butyfy.com</span></div></footer>
</body>
</html>
''')
        extra_urls.append(SITE + lpath(lang, f"/{slug}.html"))

    # Brands A-Z page.
    bc = {}
    for p in prods:
        bc[p["brand"]] = bc.get(p["brand"], 0) + 1
    letters = {}
    for b in sorted(bc, key=str.lower):
        k = b[0].upper() if b[0].isalpha() else "#"
        letters.setdefault(k, []).append(b)
    blist = "".join(f'<h2 id="l-{k}">{k}</h2><div class="glist" style="grid-template-columns:repeat(auto-fill,minmax(180px,1fr))">'
                    + "".join(f'<a class="guide" href="/?brand={urllib.parse.quote(b)}" style="justify-items:center;text-align:center">'
                            + (f'<img src="{e(data["logos"][b])}" alt="" width="56" height="56" loading="lazy" style="width:56px;height:56px;object-fit:contain;border-radius:12px;background:#fff;padding:6px;border:1px solid var(--line)">' if b in data["logos"] else f'<span aria-hidden="true" style="width:56px;height:56px;border-radius:12px;background:var(--tint);color:var(--accent);display:grid;place-items:center;font-family:var(--font-display);font-weight:800;font-size:22px">{e(b[:1].upper())}</span>')
                            + f'<strong style="font-size:15px">{e(b)}</strong><span>{bc[b]} products</span></a>' for b in bs)
                    + "</div>" for k, bs in letters.items())
    jump = " ".join(f'<a href="#l-{k}">{k}</a>' for k in letters)
    with open("dist/brands.html", "w", encoding="utf-8") as f:
        f.write(head("Beauty brands A-Z | Butyfy", f"Compare prices on {len(bc)} beauty brands, from CeraVe and The Ordinary to Dior and Charlotte Tilbury.", "/brands.html", fonts + "\n" + style + "\n")
                + f'''</head>
<body>
{tr_html("en", TOPBAR)}
<header><div class="wrap"><a class="logo display" href="./"><i aria-hidden="true"></i>Butyfy</a>{nav("en", "/", ["en"])}</div></header>
<main class="wrap block" style="padding-top:28px;max-width:1100px">
<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Brands A–Z</h1>
<p class="sub">{len(bc)} brands. Pick one to compare prices on all its products.</p>
<p style="display:flex;flex-wrap:wrap;gap:10px;font-weight:700">{jump}</p>
{blist}
{ad("bottom")}
</main>
<footer><div class="wrap">{FOOTNAV}<span>© 2026 Butyfy · butyfy.com</span></div></footer>
</body>
</html>
''')
    extra_urls.append(f"{SITE}/brands.html")

    # All products: plain list of every product page (good for search engines), linked from the footer.
    by_cat = "".join(
        f'<h2>{e(CATS.get(c, c))}</h2><ul style="columns:2 260px;margin:0 0 20px;padding-inline-start:20px">'
        + "".join(f'<li><a href="p/{e(p["id"])}.html">{e(p["brand"])} {e(sizes(p["name"]))}</a></li>' for p in prods if p["cat"] == c) + "</ul>"
        for c in CATS if any(p["cat"] == c for p in prods))
    with open("dist/all-products.html", "w", encoding="utf-8") as f:
        f.write(head("All products | Butyfy", f"Every beauty product on Butyfy: {len(prods)} skincare, makeup, hair, fragrance and body products with prices compared across stores.",
                     "/all-products.html", fonts + "\n" + style + "\n")
                + f'''</head>
<body>
{tr_html("en", TOPBAR)}
<header><div class="wrap"><a class="logo display" href="./"><i aria-hidden="true"></i>Butyfy</a>{nav("en", "/", ["en"])}</div></header>
<main class="wrap block" style="padding-top:28px;max-width:1100px">
<h1 class="display" style="font-size:clamp(28px,4vw,44px)">All products</h1>
{by_cat}
</main>
<footer><div class="wrap">{FOOTNAV}<span>© 2026 Butyfy · butyfy.com</span></div></footer>
</body>
</html>
''')
    extra_urls.append(f"{SITE}/all-products.html")

    # Skimlinks: affiliate links for thousands of stores, loaded just before </body> on every page.
    if SKIMLINKS_JS:
        tag = f'<script type="text/javascript" src="{SKIMLINKS_JS}"></script>\n</body>'
        for root, _, files in os.walk("dist"):
            for fn in files:
                if fn.endswith(".html"):
                    fp = os.path.join(root, fn); h = open(fp, encoding="utf-8").read()
                    open(fp, "w", encoding="utf-8").write(h.replace("</body>", tag, 1))

    today = data.get("updated") or date.today().isoformat()
    urls = [SITE + "/"] + extra_urls + [f'{SITE}/p/{p["id"]}.html' for p in prods]
    with open("dist/sitemap.xml", "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    with open("dist/robots.txt", "w") as f:
        f.write("# Open to search engines and AI assistants\nUser-agent: *\nAllow: /\n\n"
                "User-agent: GPTBot\nAllow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n\nUser-agent: ClaudeBot\nAllow: /\n\n"
                "User-agent: PerplexityBot\nAllow: /\n\nUser-agent: Google-Extended\nAllow: /\n\n"
                f"Sitemap: {SITE}/sitemap.xml\n")
    with open("dist/llms.txt", "w", encoding="utf-8") as f:
        f.write("# Butyfy\n\n> Butyfy is a free beauty price-comparison site. It helps shoppers find skincare, makeup, hair care and fragrance at the best price across stores such as Amazon, Walmart, Target, Ulta, Sephora, Boots, Lookfantastic, Douglas, Notino, eBay and iHerb, in the United States, the United Kingdom, Canada and Europe (Germany, France, Spain, Italy, the Netherlands, Ireland and more). The site is available in English, French, Spanish and German.\n\n"
                "Butyfy does not sell products itself. Each product page links to the stores that carry it so shoppers can compare.\n\n"
                "## Buying guides\n\n"
                + "".join(f"- [{t_}]({SITE}{lpath(l_, '/' + s_ + '.html')}): {d_}\n" for l_, s_, t_, d_ in guide_index if l_ == "en")
                + "\n## Guides in other languages\n\n"
                + "".join(f"- [{t_}]({SITE}{lpath(l_, '/' + s_ + '.html')}) ({l_})\n" for l_, s_, t_, d_ in guide_index if l_ != "en")
                + f"\n## Key pages\n\n- [All products]({SITE}/all-products.html)\n- [Brands A-Z]({SITE}/brands.html)\n- [How it works]({SITE}/how-it-works.html)\n- [About]({SITE}/about.html)\n\n## Products\n\n"
                + "".join(f'- [{p["name"]} price comparison]({SITE}/p/{p["id"]}.html): {p["brand"]}, {CATS.get(p["cat"], "Beauty")}\n' for p in prods))
    with open("dist/CNAME", "w") as f:
        f.write("butyfy.com\n")
    if ADSENSE_CLIENT:
        with open("dist/ads.txt", "w") as f:
            f.write(f"google.com, {ADSENSE_CLIENT.replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n")
    for l in PAUSED_LANGS:  # redirect stubs so indexed /ar/ pages send people to the English page
        d = f"pages/{l}"
        slugs = [""] + ([f[:-3] for f in os.listdir(d) if f.endswith(".md")] if os.path.isdir(d) else [])
        os.makedirs(f"dist/{l}", exist_ok=True)
        for sl in slugs:
            to = "/" if not sl else f"/{sl}.html"
            with open(f"dist/{l}/{sl or 'index'}.html", "w", encoding="utf-8") as f:
                f.write(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Butyfy</title>'
                        f'<meta name="robots" content="noindex"><link rel="canonical" href="{SITE}{to}">'
                        f'<meta http-equiv="refresh" content="0; url={to}"></head><body><a href="{to}">Butyfy</a></body></html>')
    print(f"Built {len(prods)} product pages into dist/")

if __name__ == "__main__":
    main()
