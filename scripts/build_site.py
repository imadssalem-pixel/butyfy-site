"""Build the Butyfy site into dist/ for GitHub Pages.

Makes: index.html, one SEO page per product (p/<id>.html), sitemap.xml,
robots.txt (open to Google and AI crawlers), llms.txt, CNAME, data/products.json.
Run: python scripts/build_site.py   (reads src/index.html and data/products.json)
"""
import hashlib, html, json, os, re, shutil, subprocess, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from taxonomy import sub_for, sub_order
from datetime import date

SITE = "https://butyfy.com"
ADSENSE_CLIENT = os.environ.get("ADSENSE_CLIENT") or "ca-pub-6187113374193637"
GA_ID = os.environ.get("GA_ID") or "G-5PMDB1RTZR"
# Google Tag Manager container (GTM-XXXXXXX), for extra tags only. Google Analytics is loaded directly by static/tags.js:
# never add a Google tag for GA_ID in Tag Manager too, or every visit is counted twice.
GTM_ID = os.environ.get("GTM_ID") or "GTM-T6RTRT89"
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
        return tip_imgs(slug)  # newer guides have no guide pin yet, but their tip pins must still show
    return (f'<figure style="margin:32px 0;text-align:center"><img src="/pin-{slug}.jpg" alt="{e(title)} - Butyfy" '
            f'width="300" height="450" loading="lazy" style="border-radius:12px;max-width:100%;height:auto" data-pin-description="{e(title)} - compare prices on butyfy.com"></figure>') + tip_imgs(slug)

THIN = set()  # product ids without any price or review (noindex, not in sitemap)
NOTES = json.load(open("data/product-notes.json", encoding="utf-8")) if os.path.exists("data/product-notes.json") else {}  # hand-written product page notes + FAQ
TIPS = json.load(open("data/pinterest-tips.json", encoding="utf-8")) if os.path.exists("data/pinterest-tips.json") else {}
def tip_imgs(slug):
    """Quick-tip graphics (also posted to Pinterest) under the matching English guide."""
    return "".join(f'<h2>Quick tip: {e(t["title"])}</h2><figure style="margin:16px 0 32px;text-align:center"><img src="/{t["slug"]}.jpg" alt="{e(t["title"])} - Butyfy tip" '
                   f'width="300" height="450" loading="lazy" style="border-radius:12px;max-width:100%;height:auto"></figure>' for t in TIPS.get(slug, []))

def tags_js():
    """static/tags.js with the IDs filled in: consent for UK/Europe plus every Google and Skimlinks tag.
    One shared file, not inline, because the published site is close to the 1 GB GitHub Pages limit."""
    js = open("static/tags.js", encoding="utf-8").read()
    ver = hashlib.md5(open("static/choices.js", "rb").read()).hexdigest()[:8]
    for k, v in {"CHOICES": f"/choices.js?v={ver}", "GTM": GTM_ID, "GA": GA_ID, "ADSENSE": ADSENSE_CLIENT, "SKIM": SKIMLINKS_JS}.items():
        js = js.replace("{{" + k + "}}", v or "")
    return js

TAGS_VER = hashlib.md5(tags_js().encode()).hexdigest()[:8]
SKIM_MARK = "<i data-skim hidden></i>\n</body>"  # static/tags.js loads Skimlinks on pages with this mark

def head(title, desc, path, extra="", lang="en", alts=None):
    # The meta tag proves site ownership to AdSense without running anything.
    ads = (f'<meta name="google-adsense-account" content="{ADSENSE_CLIENT}">\n' if ADSENSE_CLIENT else "") + f'<script src="/tags.js?v={TAGS_VER}" defer></script>\n'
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
<meta name="p:domain_verify" content="027d13fda8b4b40795140b8fdf8afa59"/>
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

EARN_RE = re.compile(r"awin1\.com|[?&]campid=|[?&]tag=butyfy|sovrn\.co|celixi\.com", re.I)
def earns(o):
    """Emad 2026-12-16: on equal prices, stores that pay us (Amazon tag, eBay Partner Network, Awin, Sovrn, Celixi) go first."""
    return bool(EARN_RE.search(o.get("url") or ""))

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

def ship_info(o, rg):
    """(total incl. standard delivery or None when the fee is unknown, free delivery?, fast?, free-returns days)
    for the store table's sort and filters. Only real data from data/stores.json."""
    sh = o.get("ship") or {}
    p, ff, fee = o.get("price"), sh.get("free_from"), sh.get("fee")
    free = p is not None and ff is not None and (ff == 0 or p >= ff)
    total = p if free else (round(p + fee, 2) if p is not None and fee is not None else None)
    days = str(sh.get("days") or "")
    fast = bool(days) and max(int(x) for x in re.findall(r"\d+", days) or ["99"]) <= 2
    return total, free, fast, sh.get("returns")

def ship_sigs(o):
    sh = o.get("ship") or {}
    out = f'<span class="sig">Delivery in {e(str(sh["days"]))} days</span>' if sh.get("days") else ""
    if sh.get("returns"):
        out += f'<span class="sig">Free returns ({int(sh["returns"])} days)</span>'
    return out

def sort_bar(offs, rg):
    """Sort by price / total with delivery, plus delivery filters that only show when a store qualifies.
    static/extras.js does the sorting; without JS the list stays sorted by price."""
    priced = [o for o in offs if o.get("price") is not None]
    if len(priced) < 2:
        return ""
    info = [ship_info(o, rg) for o in priced]
    btn = lambda attr, label: f'<button type="button" {attr} aria-pressed="false">{label}</button>'
    f = ""
    if any(i[1] for i in info):
        f += btn('data-f="free"', "Free delivery")
    if any(i[2] for i in info):
        f += btn('data-f="fast"', "Fast delivery")
    if any(i[3] for i in info):
        f += btn('data-f="ret"', "Free returns")
    tot = btn('data-sort="t"', "Total with delivery") if any(i[0] is not None for i in info) else ""
    if not tot and not f:
        return ""
    return (f'<div class="xsort" role="group" aria-label="Sort and filter stores"><span>Sort:</span>'
            f'<button type="button" data-sort="p" aria-pressed="true">Price</button>{tot}'
            + (f'<span class="xsep"></span>{f}' if f else "") + '</div>')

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

# Product page layout (2026-12-16): photo + price box side by side, "Top 10" side column on wide screens.
PCSS = ("<style>.ppage{max-width:1180px}.pgrid{display:grid;gap:24px;align-items:start}.pmain{min-width:0}"
        ".ptop{display:grid;gap:16px;align-items:start}@media(min-width:720px){.ptop{grid-template-columns:minmax(0,300px) minmax(0,1fr)}.ptop>div:first-child:empty{display:none}.ptop:has(>div:first-child:empty){grid-template-columns:1fr}}"
        "@media(min-width:1000px){.pgrid{grid-template-columns:minmax(0,1fr) 300px}.pside{position:sticky;top:84px}}</style>")
FORM = "https://docs.google.com/forms/d/e/1FAIpQLSep87vCXJ_NKR_T5prqxwJVhqGTq9BnsAjCS_B9Gz8kbrb-7w/viewform?usp=pp_url&entry.864535522="
ADS = json.load(open("data/ads.json", encoding="utf-8")) if os.path.exists("data/ads.json") else {}
FEATURED_BRAND = "Celixi"  # Emad's own brand: labelled "Featured", never in the brand logo rows
DUPES = json.load(open("data/dupes.json", encoding="utf-8")) if os.path.exists("data/dupes.json") else {}
NAV = '<nav aria-label="Main"><a href="/">Deals</a><a href="/brands.html">Brands</a><a href="/guides.html">Guides</a><a href="/how-it-works.html">How it works</a><!--LANGS--></nav>'
FOOTNAV = '<nav aria-label="Footer"><a href="/all-products.html">All products</a><a href="/brands.html">Brands</a><a href="/guides.html">Guides</a><a href="/how-it-works.html">How it works</a><a href="/about.html">About</a><a href="/privacy.html">Privacy &amp; cookies</a><a href="/contact.html">Contact</a><a href="https://www.tiktok.com/@butyfy" rel="me noopener" target="_blank">TikTok</a></nav>'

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
    for pg in ("/guides.html", "/how-it-works.html", "/about.html", "/privacy.html", "/contact.html"):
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
        # Regions where the product is on a real deal, for the "Deals only" filter on the home page:
        # a real price drop, a Walmart Rollback/Clearance tag, or a price 10%+ under the store's own
        # list price (fake "was" prices left out, same rule as the Coupons page).
        dz = sorted(rg for rg, offers in (p.get("offers") or {}).items()
                    if (rg in dl and dl[rg] != "fake") or any(
                        o.get("price") is not None and not (o.get("deal") or {}).get("fake") and (
                            o.get("tag") or (o.get("was") and o["price"] * 1.1 < o["was"] <= o["price"] * 4))
                        for o in offers))
        if dl or dz:
            p = {**p, **({"dl": dl} if dl else {}), **({"dz": dz} if dz else {})}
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
    # Stores with a live official code or offer, per region (data/offers.json from awin_offers.py):
    # their products count as deals in the "Deals only" filter.
    cs = {}
    try:
        today = date.today().isoformat()
        for o in json.load(open("data/offers.json", encoding="utf-8")) if os.path.exists("data/offers.json") else []:
            if o.get("store") and (not o.get("end") or o["end"] >= today):
                for rg in o.get("regions") or REGIONS:
                    cs.setdefault(rg, set()).add(o["store"])
    except (ValueError, OSError):
        pass
    if cs:
        d["cs"] = {rg: sorted(v) for rg, v in cs.items()}
    return d

def home_files():
    """Small data files the home page loads instead of the big products.json (home view, search list, card
    details). Made by the page's own script (scripts/home_lists.js, Node), so the order rules live only in
    src/index.html. If this fails, the page falls back to products.json."""
    try:
        subprocess.run(["node", "scripts/home_lists.js", *REGIONS], check=True)
    except (OSError, subprocess.CalledProcessError) as x:
        print("WARNING: home files not built, the home page will load the full list:", x)

def main():
    tpl = open("src/index.html", encoding="utf-8").read()
    style = re.search(r"<style>.*?</style>", tpl, re.S).group(0)
    fonts = re.search(r'<link rel="stylesheet"[^>]+>', tpl).group(0)
    body = tpl[tpl.index('<div id="app">'):]
    data = json.load(open("data/products.json", encoding="utf-8"))
    # Emad 2026-12-16: the products in the "Amazon direct links" sheet (top 100 US best sellers,
    # data/amazon-asins.json) lead their category on the home page and category pages.
    try:
        tops = set(json.load(open("data/amazon-asins.json", encoding="utf-8")))
    except (OSError, ValueError):
        tops = set()
    for p in data["products"]:
        if p["id"] in tops:
            p["top"] = 1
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
    # List a domain only if that service has an icon for it: otherwise shoppers get a grey globe and the browser logs a 404.
    # A brand that isn't listed shows its first letter.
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
    home_files()
    extra_urls = []
    # Favicon and app icons (static/) go to the site root.
    for f in os.listdir("static"):
        shutil.copy(os.path.join("static", f), os.path.join("dist", f))
    with open("dist/tags.js", "w", encoding="utf-8") as f:
        f.write(tags_js())

    # Home page (product links for crawlers live on all-products.html).
    body_out = ads_in(body)
    body_out = body_out.replace('<script>', '<script>window.BUTYFY_ADS=' + json.dumps({"client": ADSENSE_CLIENT, "feed": (ADS.get("feed") or ADS.get("default") or "").strip()}) + ';</script>\n<script>', 1)
    org = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": SITE + "/#website", "name": "Butyfy", "url": SITE + "/", "publisher": {"@id": SITE + "/#org"},
         "inLanguage": ["en"] + list(I18N)},
        {"@type": "Organization", "@id": SITE + "/#org", "name": "Butyfy", "url": SITE + "/", "logo": SITE + "/icon-512.png",
         "description": "Butyfy compares beauty product prices across online stores so shoppers find the best price.",
         "sameAs": ["https://www.pinterest.com/butyfyeg/", "https://www.tiktok.com/@butyfy"]}]}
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
        pic = (f'<img src="{e(q["image"])}" alt="" loading="lazy" style="width:100%;height:100%;object-fit:contain;padding:7%;box-sizing:border-box;background:#fff;mix-blend-mode:multiply">' if q.get("image")
               else f'<span style="font:800 32px var(--font-display);color:var(--accent)">{e(q["brand"][:1].upper())}</span>')
        badge = ('<span style="justify-self:start;font-size:10px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:2px 7px;border-radius:6px;background:var(--tint);color:var(--accent)">Featured</span>'
                 if q["brand"] == FEATURED_BRAND else "")
        return (f'<a href="{e(q["id"])}.html" style="display:grid;gap:4px;text-decoration:none;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:8px">{badge}'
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
            pic = (f'<img src="{e(q["image"])}" alt="" loading="lazy" style="width:100%;height:100%;object-fit:contain;padding:7%;box-sizing:border-box;background:#fff;mix-blend-mode:multiply">' if q.get("image")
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
    # Emad 2026-12-15: Celixi (his own brand) sits between the competitors in "Compare with similar" (3rd spot), labelled Featured.
    feat = [q for q in sorted(prods, key=rank_key) if q["brand"] == FEATURED_BRAND]
    def feat_pick(p):
        if p["brand"] == FEATURED_BRAND:
            return None
        same = [q for q in feat if q["cat"] == p["cat"] and (q.get("sub") or "") == (p.get("sub") or "")]
        return (same or [q for q in feat if q["cat"] == p["cat"]] or [None])[0]
    def strip_html(title, items):
        if not items:
            return ""
        return (f'<section style="margin-top:28px"><h2 class="display" style="font-size:22px;margin:0 0 12px">{e(title)}</h2>'
                f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px">{"".join(mini(q) for q in items)}</div></section>')
    def related(p):
        same = [q for q in groups.get((p["brand"].lower(), base_name(p["name"])), []) if q["id"] != p["id"]][:8]
        seen, comp = {p["brand"].lower(), FEATURED_BRAND.lower()}, []
        for q in by_type.get((p["cat"], p.get("sub") or ""), []) + by_type.get((p["cat"], ""), []):
            if q["brand"].lower() not in seen:
                seen.add(q["brand"].lower()); comp.append(q)
            if len(comp) >= 10:
                break
        if len(comp) < 10:  # fill from the whole category
            for q in sorted((x for x in prods if x["cat"] == p["cat"]), key=rank_key):
                if q["brand"].lower() not in seen:
                    seen.add(q["brand"].lower()); comp.append(q)
                if len(comp) >= 10:
                    break
        fp = feat_pick(p)
        if fp:
            comp.insert(min(2, len(comp)), fp)
        skip = {q["id"] for q in same} | {p["id"]}
        brand = [q for q in by_brand.get(p["brand"].lower(), []) if q["id"] not in skip][:10]
        return (dupes_html(p) + strip_html("Other sizes", same) + strip_html(f"Compare with similar {CATS.get(p['cat'], 'beauty').lower()}", comp)
                + strip_html(f"More from {p['brand']}", brand))
    def top10(p):
        """'Top 10 in this category' side box (Emad 2026-12-16, idealo style): best sellers of the same type,
        one per brand, Celixi 3rd (Featured). Prices are for the visitor's region (static/extras.js fills data-pr)."""
        sub = p.get("sub") or ""
        pool = by_type.get((p["cat"], sub), []) if len(by_type.get((p["cat"], sub), [])) >= 5 else sorted((x for x in prods if x["cat"] == p["cat"]), key=rank_key)
        seen, items = {p["brand"].lower(), FEATURED_BRAND.lower()}, []
        for q in pool:
            if q["brand"].lower() not in seen:
                seen.add(q["brand"].lower()); items.append(q)
            if len(items) >= 10:
                break
        fp = feat_pick(p)
        if fp and fp["id"] != p["id"]:
            items.insert(min(2, len(items)), fp)
        items = items[:10]
        if len(items) < 3:
            return ""
        def pm(q):
            out = {}
            for rg in REGIONS:
                pr = [o["price"] for o in q["offers"].get(rg, []) if o.get("price") is not None]
                if pr:
                    out[rg] = round(min(pr), 2)
            return out
        lis = []
        for i, q in enumerate(items):
            m = pm(q)
            pic = (f'<img src="{e(q["image"])}" alt="" loading="lazy" width="44" height="44">' if q.get("image") else f'<span class="ini">{e(q["brand"][:1].upper())}</span>')
            lis.append(f'<li><a href="{e(q["id"])}.html"><b>{i + 1}</b>{pic}<span class="tn"><small>{e(q["brand"])}'
                       + (' · Featured' if q["brand"] == FEATURED_BRAND else "") + f'</small>{e(sizes(q["name"]))}</span>'
                       f'<span class="tf" data-pr="{e(json.dumps(m))}">{"from " + money(m["US"], "US") if "US" in m else ""}</span></a></li>')
        return (f'<aside class="pside"><section class="card xtop10"><h2>Top 10 in {e(sub or CATS.get(p["cat"], "beauty"))}</h2>'
                f'<ol>{"".join(lis)}</ol></section></aside>')
    # Crawlable hub pages (brand + category). Filter URLs (?brand=, ?cat=) are blocked in robots.txt,
    # so breadcrumbs and the Brands page link to these static pages instead (Search Console 2026-12-15:
    # 6,000+ product pages "discovered, not indexed" because Google found them only through the sitemap).
    hslug = lambda t: re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-") or "x"
    brand_url = {}
    for b, items in by_brand.items():
        if len(items) >= 2:
            brand_url[b] = f"/b/{hslug(items[0]['brand'])}.html"
    cat_url = lambda c, sub="": f"/c/{c}.html" if not sub else f"/c/{c}-{hslug(sub)}.html"
    # One page per product, prices for every region as plain HTML tables plus Product schema.
    for p in prods:
        sections, offers_ld, eu_ld = [], [], []
        for rg, (rname, cur, _) in REGIONS.items():
            offs = sorted(p["offers"].get(rg, []), key=lambda o: (o.get("price") is None, o.get("price") or 0, not earns(o), store_rank(o["source"])))[:5]  # Emad: 5 cheapest only
            if not offs:
                continue
            priced = [o for o in offs if o.get("price") is not None]
            def row_attrs(o):
                t, fr, fa, rt = ship_info(o, rg)
                return (f' data-p="{o["price"]}" data-t="{"" if t is None else t}"' + (' data-free="1"' if fr else "")
                        + (' data-fast="1"' if fa else "") + (' data-ret="1"' if rt else "")) if o.get("price") is not None else ""
            rows = "".join(f'<li{f' class="srow pr{i + 1}"' if o.get("price") is not None else ' class="srow"'}{row_attrs(o)}><div class="sinfo"><b>{e(o["source"])}</b>{"<span class=best>Lowest price</span>" if i == 0 and len(priced) > 1 else ""}'
                           + (f'<span class="sig">{unit_price(o["price"], p.get("size"), rg)}</span>' if o.get("price") is not None and p.get("size") else "")
                           + deal_flag(o, rg) + trust_note(o) + door_price(o, rg) + ship_sigs(o) + '</div>'
                           f'<div class="sbuy">'
                           + (f'<span class="price">{money(o["price"], rg)}</span>' if o.get("price") is not None else "")
                           + f'<a href="{e(o["url"])}" rel="sponsored noopener" target="_blank">{"Go to store" if o.get("price") is not None else "See price"}</a>'
                           f'<button type="button" class="xbasket xbs" data-id="{e(p["id"])}" data-store="{e(o["source"])}" aria-label="Add to basket at {e(o["source"])}">+ Basket</button></div></li>' for i, o in enumerate(offs))
            hi = priced[-1]["price"] if priced else 0
            pct = round((hi - priced[0]["price"]) / hi * 100) if hi else 0
            summary = (f'<p class="xlbl">Lowest price today</p><p class="xbig"><strong>{money(priced[0]["price"], rg)}</strong> <span>at {e(priced[0]["source"])}</span></p>'
                       + (f'<p class="xsave">You save {money(hi - priced[0]["price"], rg)} (&minus;{pct}%) <span>compared with the most expensive of {len(priced)} stores</span></p>' if len(priced) > 1 and pct >= 1 else "")
                       if priced else f'<p class="xlbl">See today’s price at {len(offs)} {"store" if len(offs) == 1 else "stores"}</p>')
            sections.append(f'<section class="card buybox" data-region="{rg}">{summary}<h2>Where to buy in {rname}</h2>'
                            f'{sort_bar(offs, rg)}<ul class="offers">{rows}</ul>{wait_html((p.get("wait") or {}).get(rg))}</section>')
            if priced:
                ao = {"@type": "AggregateOffer", "priceCurrency": cur, "lowPrice": priced[0]["price"],
                      "highPrice": priced[-1]["price"], "offerCount": len(priced)}
                if rg == "EU":
                    eu_ld = [ao]  # "Other Europe" is no country; used only when no named country has a price
                else:
                    ao["areaServed"] = {"@type": "Country", "name": "GB" if rg == "UK" else rg}
                    offers_ld.append(ao)
        cat = CATS.get(p["cat"], "Beauty")
        ld = {"@context": "https://schema.org", "@type": "Product", "name": p["name"], "brand": {"@type": "Brand", "name": p["brand"]},
              "category": cat, "url": f'{SITE}/p/{p["id"]}.html'}
        offers_ld = offers_ld or eu_ld
        if offers_ld:
            # Product snippet in Google ("$X to $Y from N stores"): AggregateOffer is Google's markup for
            # comparison sites. US first, since Google shows the first offer on English results.
            ld["offers"] = offers_ld if len(offers_ld) > 1 else offers_ld[0]
        code = re.sub(r"\D", "", str(p.get("upc") or p.get("ean") or ""))
        if len(code) in (8, 12, 13, 14):  # barcode from the Walmart / Awin match
            ld[f"gtin{len(code)}"] = code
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
        us = sorted([o for o in p["offers"].get("US", []) if o.get("price") is not None], key=lambda o: o["price"])
        stores = sorted({o["source"] for v in p["offers"].values() for o in v})
        # Snippet for Google and AI answers (2026-12-26): say where it is cheapest and the next prices, in the
        # shopper's words, instead of listing store names alphabetically (that showed UK stores on US products).
        best_by = {}
        for o in us:
            best_by.setdefault(o["source"], o["price"])
        if len(best_by) >= 2:
            (s1, v1), *rest = list(best_by.items())
            also = ", ".join(f"{s} {money(v, 'US')}" for s, v in rest[:2])
            d = (f'{p["brand"]} {p["name"]}: lowest US price today {money(v1, "US")} at {s1}; also {also}. '
                 f'Compare {len(best_by)} stores free on Butyfy.')
        elif best_by:
            s1, v1 = next(iter(best_by.items()))
            d = f'{p["brand"]} {p["name"]}: {money(v1, "US")} at {s1} today. Compare prices from different stores free on Butyfy.'
        else:
            other = sorted(((o["price"], o["source"], rg) for rg, v in p["offers"].items() for o in v if o.get("price") is not None and rg in REGIONS))
            d = (f'{p["brand"]} {p["name"]}: from {money(other[0][0], other[0][2])} at {other[0][1]} today. Compare prices from different stores free on Butyfy.'
                 if other else f'{p["name"]} by {p["brand"]}: compare prices at {", ".join(stores[:4]) or "top stores"}.')
        if ld.get("@graph") and ld["@graph"][0].get("@type") == "Product":
            ld["@graph"][0]["description"] = d
        note = NOTES.get(p["id"]) or {}
        low_txt = f'The lowest US price on Butyfy today is {money(us[0]["price"], "US")} at {us[0]["source"]}.' if us else ""
        note_faq = [(q, a.replace("{lowest_us}", low_txt).replace("  ", " ").strip()) for q, a in note.get("faq", [])]
        note_html = (note.get("html", "") + ("<h2>Questions people ask</h2>" + "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in note_faq) if note_faq else "")) if note else ""
        if note_faq:
            faq_node = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in note_faq]}
            if ld.get("@graph"):
                ld["@graph"].append(faq_node)
            else:
                ld = {"@context": "https://schema.org", "@graph": [{k: v for k, v in ld.items() if k != "@context"}, faq_node]}
        # AdSense "low value content" (2026-12-22): pages with no real price anywhere and no reviews are
        # near-identical "See price" pages. Keep them for shoppers but keep them out of Google's index
        # and the sitemap until a store feed gives them a price.
        thin = not any(o.get("price") is not None for v in p["offers"].values() for o in v) and not prv
        if thin:
            THIN.add(p["id"])
        page = (head(f'{p["brand"]} {p["name"]} price comparison | Butyfy', d, f'/p/{p["id"]}.html',
                     fonts + "\n" + style + PCSS + ('\n<meta name="robots" content="noindex,follow">' if thin else "") + f'\n<script type="application/ld+json">{json.dumps(ld)}</script>\n')
                + f'''</head>
<body>
{tr_html("en", TOPBAR)}
<header><div class="wrap"><a class="logo display" href="../"><i aria-hidden="true"></i>Butyfy</a>{nav("en", "/", ["en"])}</div></header>
<main class="wrap block ppage" style="padding-top:28px">
<div class="pgrid"><div class="pmain">
<p class="brand"><a href="../" style="color:inherit">Home</a> › <a href="..{cat_url(p["cat"])}" style="color:inherit">{e(cat)}</a> › <a href="..{cat_url(p["cat"], p["sub"])}" style="color:inherit">{e(p["sub"])}</a>{f' · <a href="..{brand_url[p["brand"].lower()]}" style="color:inherit">More from {e(p["brand"])}</a>' if p["brand"].lower() in brand_url else ""}</p>
{f'<p style="margin:0"><span style="display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 8px;border-radius:6px;background:var(--tint);color:var(--accent)">{e(p["sponsored"])}</span></p>' if p.get("sponsored") else ""}
<h1 class="display" style="font-size:clamp(28px,4vw,44px)">{e(p["brand"])} {e(sizes(p["name"]))}</h1>
<p class="sub">{e(p["brand"])} · {e(cat)}. Stores set their own prices, which can change.</p>
<div class="ptop"><div>{f'<div style="max-width:360px;aspect-ratio:1;border-radius:16px;background:#fff;border:1px solid var(--line);margin:8px 0 4px;padding:12px;box-sizing:border-box"><img src="{e(p.get("image_large") or p["image"])}" alt="{e(p["brand"])} {e(p["name"])}" width="336" height="336" style="width:100%;height:100%;object-fit:contain;display:block;mix-blend-mode:multiply" fetchpriority="high"></div>' + (f'<p class="sub" style="font-size:12px;margin:0 0 16px">Photo: <a href="{e(p["image_credit"])}" rel="nofollow">Open Beauty Facts</a>, <a href="https://creativecommons.org/licenses/by-sa/3.0/" rel="license nofollow">CC BY-SA 3.0</a></p>' if p.get("image_credit") else '<div style="height:12px"></div>') if p.get("image") else ""}</div><div id="regions" style="display:grid;gap:16px">{"".join(sections)}</div></div>
<div id="xtop"></div>
{ad("product")}
{f'<section class="card pnote" style="margin-top:16px">{note_html}</section>' if note_html else ""}
{related(p)}
{reviews_html(p, reviews.get(p["id"]) or [])}
</div>{top10(p)}</div>
</main>
<footer><div class="wrap">{FOOTNAV}<span>We help you find your products at the best price across all platforms.</span><span>© 2026 Butyfy · butyfy.com</span></div></footer>
<script>
(function(){{var tz="";try{{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||""}}catch(e){{}}
var CA=/^America\\/(Toronto|Vancouver|Edmonton|Winnipeg|Halifax|St_Johns|Regina|Montreal|Moncton|Glace_Bay|Goose_Bay|Whitehorse|Yellowknife|Iqaluit|Dawson_Creek|Fort_Nelson|Swift_Current|Rankin_Inlet|Resolute|Cambridge_Bay|Inuvik|Atikokan|Creston|Dawson)$/.test(tz);var ME={{}};var EUC={{"Europe/Berlin":"DE","Europe/Busingen":"DE","Europe/Paris":"FR","Europe/Madrid":"ES","Atlantic/Canary":"ES","Africa/Ceuta":"ES","Europe/Rome":"IT","Europe/Amsterdam":"NL","Europe/Dublin":"IE"}};var r=ME[tz]||EUC[tz]||(tz==="Europe/London"?"UK":tz.indexOf("Europe/")===0?"EU":CA?"CA":"US");try{{r=localStorage.getItem("butyfy-region")||r}}catch(e){{}}
var box=document.getElementById("regions"),s=box.querySelector('[data-region="'+r+'"]')||box.querySelector('[data-region="US"]')||box.firstElementChild;if(s){{[].forEach.call(box.children,function(x){{if(x!==s)x.style.display="none"}});}}}})();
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
                    + "".join(f'<a class="guide" href="{brand_url.get(b.lower()) or "/p/" + by_brand[b.lower()][0]["id"] + ".html"}" style="justify-items:center;text-align:center">'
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

    # Hub pages: one per brand (2+ products), category and subcategory. Real product cards first,
    # then a plain list so every product page has a crawlable link path: home > hub > product.
    os.makedirs("dist/b", exist_ok=True); os.makedirs("dist/c", exist_ok=True)
    def hub(path, title, desc, h1, intro, items, crumbs="", flt=""):
        items = sorted(items, key=rank_key)
        # Link to the home page's filter sidebar for this hub (a #hash link, so no crawlable filter URL).
        fl = f'<p style="margin:0 0 14px"><a href="/#{e(flt)}" style="font-weight:600">Filter by price, store and size →</a></p>' if flt else ""
        cards = "".join(mini(q).replace('<a href="', '<a href="../p/', 1) for q in items[:120])
        rest = ("<h2 class=\"display\" style=\"font-size:20px;margin:28px 0 10px\">More products</h2>"
                '<ul style="columns:2 260px;margin:0;padding-inline-start:20px">'
                + "".join(f'<li><a href="../p/{e(q["id"])}.html">{e(q["brand"])} {e(sizes(q["name"]))}</a></li>' for q in items[120:]) + "</ul>") if len(items) > 120 else ""
        with open("dist" + path, "w", encoding="utf-8") as f:
            f.write(head(title, desc, path, fonts + "\n" + style + "\n") + f'''</head>
<body>
{tr_html("en", TOPBAR)}
<header><div class="wrap"><a class="logo display" href="/"><i aria-hidden="true"></i>Butyfy</a>{nav("en", "/", ["en"])}</div></header>
<main class="wrap block" style="padding-top:28px;max-width:1100px">
<p class="brand"><a href="/" style="color:inherit">Home</a>{crumbs}</p>
<h1 class="display" style="font-size:clamp(26px,4vw,40px)">{e(h1)}</h1>
<p class="sub">{intro}</p>
{fl}
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px">{cards}</div>
{rest}
{ad("bottom")}
</main>
<footer><div class="wrap">{FOOTNAV}<span>© 2026 Butyfy · butyfy.com</span></div></footer>
</body>
</html>
''')
        extra_urls.append(SITE + path)
    for b, path in brand_url.items():
        items = by_brand[b]; name = items[0]["brand"]
        cs = sorted({CATS.get(q["cat"], q["cat"]).lower() for q in items})
        hub(path, f"{name} prices compared | Butyfy", f"Compare prices on {len(items)} {name} products ({', '.join(cs)}) across stores in the US, UK, Canada and Europe.",
            f"{name}", f"{len(items)} {e(name)} products. Pick one to compare prices across stores.", items,
            ' › <a href="/brands.html" style="color:inherit">Brands</a>', urllib.parse.urlencode({"brand": name}))
    subs = {}
    for q in prods:
        subs.setdefault(q["cat"], {}).setdefault(q.get("sub") or "", []).append(q)
    hub_list = ""
    for c, cn in CATS.items():
        if c not in subs:
            continue
        allc = [q for v in subs[c].values() for q in v]
        sl = [(sb, v) for sb, v in sorted(subs[c].items(), key=lambda kv: -len(kv[1])) if sb]
        links = " · ".join(f'<a href="..{cat_url(c, sb)}">{e(sb)}</a>' for sb, v in sl)
        hub(cat_url(c), f"{cn}: compare prices | Butyfy", f"Compare prices on {len(allc)} {cn.lower()} products across stores in the US, UK, Canada and Europe.",
            cn, (links + "<br>" if links else "") + f"{len(allc)} products, most popular first.", allc, flt=urllib.parse.urlencode({"cat": c}))
        for sb, v in sl:
            hub(cat_url(c, sb), f"{sb} ({cn}): compare prices | Butyfy", f"Compare prices on {len(v)} {sb.lower()} products across stores in the US, UK, Canada and Europe.",
                sb, f"{len(v)} products, most popular first.", v, f' › <a href="{cat_url(c)}" style="color:inherit">{e(cn)}</a>', urllib.parse.urlencode({"cat": c, "sub": sb}))
        hub_list += (f'<h2><a href="{cat_url(c)}">{e(cn)}</a> <span style="font-size:14px;color:var(--muted)">{len(allc)}</span></h2><p>'
                     + " · ".join(f'<a href="{cat_url(c, sb)}">{e(sb)}</a> ({len(v)})' for sb, v in sl) + "</p>")
    with open("dist/all-products.html", "w", encoding="utf-8") as f:
        f.write(head("All products by category | Butyfy", f"Every beauty product on Butyfy: {len(prods)} skincare, makeup, hair, fragrance and body products with prices compared across stores.",
                     "/all-products.html", fonts + "\n" + style + "\n")
                + f'''</head>
<body>
{tr_html("en", TOPBAR)}
<header><div class="wrap"><a class="logo display" href="./"><i aria-hidden="true"></i>Butyfy</a>{nav("en", "/", ["en"])}</div></header>
<main class="wrap block" style="padding-top:28px;max-width:1100px">
<h1 class="display" style="font-size:clamp(28px,4vw,44px)">All products</h1>
<p class="sub">{len(prods)} products in {len(subs)} categories. See also <a href="/brands.html">brands A–Z</a>.</p>
{hub_list}
</main>
<footer><div class="wrap">{FOOTNAV}<span>© 2026 Butyfy · butyfy.com</span></div></footer>
</body>
</html>
''')
    extra_urls.append(f"{SITE}/all-products.html")

    # Skimlinks: affiliate links for thousands of stores, loaded just before </body> on every page.
    if SKIMLINKS_JS:
        tag = SKIM_MARK
        for root, _, files in os.walk("dist"):
            for fn in files:
                if fn.endswith(".html"):
                    fp = os.path.join(root, fn); h = open(fp, encoding="utf-8").read()
                    open(fp, "w", encoding="utf-8").write(h.replace("</body>", tag, 1))

    today = data.get("updated") or date.today().isoformat()
    # lastmod only where it is true (Google ignores a lastmod that changes on every build): a product's
    # latest price change from data/price-history.json; hub/guide pages get none. Split by type so
    # Search Console shows indexing per sitemap; sitemap.xml (already submitted) becomes the index.
    ph = json.load(open("data/price-history.json", encoding="utf-8")) if os.path.exists("data/price-history.json") else {}
    def plast(pid):
        ds = [h[0] for v in (ph.get(pid) or {}).values() if isinstance(v, dict) for h in v.get("h", [])]
        return max(ds) if ds else None
    def urlset(rows):
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"<url><loc>{u}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>\n" for u, d in rows) + "</urlset>\n")
    hubs = [u for u in extra_urls if "/b/" in u or "/c/" in u]
    pages = [(SITE + "/", today)] + [(u, None) for u in extra_urls if u not in set(hubs)]
    prod_rows = [(f'{SITE}/p/{p["id"]}.html', plast(p["id"])) for p in prods if p["id"] not in THIN]
    maps = {"sitemap-pages.xml": pages, "sitemap-hubs.xml": [(u, None) for u in hubs]}
    for i in range(0, len(prod_rows), 5000):
        maps[f"sitemap-products-{i // 5000 + 1}.xml"] = prod_rows[i:i + 5000]
    for fn, rows in maps.items():
        open(f"dist/{fn}", "w").write(urlset(rows))
    with open("dist/sitemap.xml", "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"<sitemap><loc>{SITE}/{fn}</loc></sitemap>\n" for fn in maps) + "</sitemapindex>\n")
    with open("dist/robots.txt", "w") as f:
        # Filter URLs (?brand=, ?cat=, ?sub=, ?q=) are views of the home page with a canonical to it. Google
        # reported 539 "alternate page" and 8 "soft 404" (empty brand views) on 2026-12-14 and they use crawl
        # budget that the 6,000+ product pages need, so crawlers skip them. Product and guide pages stay open.
        nofilter = "Disallow: /*?brand=\nDisallow: /*?cat=\nDisallow: /*?sub=\nDisallow: /*?q=\n"
        f.write("# Open to search engines and AI assistants\n"
                + "".join(f"User-agent: {ua}\nAllow: /\n{nofilter}\n" for ua in
                          ["*", "GPTBot", "OAI-SearchBot", "ClaudeBot", "PerplexityBot", "Google-Extended"])
                + f"Sitemap: {SITE}/sitemap.xml\n")
    with open("dist/llms.txt", "w", encoding="utf-8") as f:
        f.write("# Butyfy\n\n> Butyfy is a free beauty price-comparison site. It helps shoppers find skincare, makeup, hair care and fragrance at the best price across stores such as Amazon, Walmart, Target, Ulta, Sephora, Boots, Lookfantastic, Douglas, Notino, eBay and iHerb, in the United States, the United Kingdom, Canada and Europe (Germany, France, Spain, Italy, the Netherlands, Ireland and more). The site is available in English, French, Spanish and German.\n\n"
                "Butyfy does not sell products itself. Each product page links to the stores that carry it so shoppers can compare.\n\n"
                "## Buying guides\n\n"
                + "".join(f"- [{t_}]({SITE}{lpath(l_, '/' + s_ + '.html')}): {d_}\n" for l_, s_, t_, d_ in guide_index if l_ == "en")
                + "\n## Guides in other languages\n\n"
                + "".join(f"- [{t_}]({SITE}{lpath(l_, '/' + s_ + '.html')}) ({l_})\n" for l_, s_, t_, d_ in guide_index if l_ != "en")
                + f"\n## Key pages\n\n- [All products]({SITE}/all-products.html)\n- [Brands A-Z]({SITE}/brands.html)\n- [How it works]({SITE}/how-it-works.html)\n- [About]({SITE}/about.html)\n- [Contact]({SITE}/contact.html)\n\n## Products\n\n"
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
