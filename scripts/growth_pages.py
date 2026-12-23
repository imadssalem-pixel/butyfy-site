"""Traffic pages (Emad 2026-12-21: "start bringing traffic, new ideas, creative and innovative").

  /beauty-price-index.html          live data report: how much the same beauty product's price differs between
                                    stores (press / blogger / Reddit magnet, Dataset JSON-LD for Google Dataset Search)
  /data/beauty-price-index.csv      the same data as a free download, so journalists and bloggers can cite it
  /viral-beauty-products.html       TikTok-famous beauty products with today's cheapest store
  dist/growth/posts.json            ready-made social posts (real prices only) for scripts/bluesky_post.py

Built from scripts/build_extras.py (build(x) gets that module, for page(), tile(), price_map() and friends).
Only real prices from the build. Outliers (different sizes, bundles, odd listings) are left out of the index:
both prices must be at least 3 and the dearer one at most 2.5x the cheaper one.
"""
import csv, json, os, re, statistics
from datetime import date

RG = "US"
MIN_PRICE, MAX_RATIO = 3.0, 2.5

# (words that must all appear in brand + name, short label, why people talk about it)
VIRAL = [
    ("sol de janeiro bum bum cream", "Sol de Janeiro Brazilian Bum Bum Cream", "The pistachio-caramel scent that took over TikTok body-care routines."),
    ("glow recipe watermelon", "Glow Recipe Watermelon Glow", "The pink bottle behind a thousand glass-skin videos."),
    ("mighty patch", "Hero Mighty Patch", "Hydrocolloid pimple patches people swear work overnight."),
    ("laneige lip sleeping mask", "Laneige Lip Sleeping Mask", "The overnight lip mask that keeps selling out."),
    ("power grip primer", "e.l.f. Power Grip Primer", "The sticky gel primer that went viral as a high-end dupe."),
    ("soft pinch", "Rare Beauty Soft Pinch Liquid Blush", "One dot is enough: the most talked-about blush online."),
    ("snail mucin", "COSRX Snail Mucin Essence", "The K-beauty essence that made 'snail' a skincare word."),
    ("glow deep serum", "Beauty of Joseon Glow Deep Serum", "Rice and arbutin serum loved for dull skin."),
    ("relief sun", "Beauty of Joseon Relief Sun", "The light Korean sunscreen people switched to from heavy SPFs."),
    ("dewy skin cream", "Tatcha The Dewy Skin Cream", "Rich, glowy cream often shown in 'worth it' reviews."),
    ("halo glow", "e.l.f. Halo Glow Liquid Filter", "The budget glow filter compared to luxury versions."),
    ("lip injection", "Too Faced Lip Injection", "The tingling plumping gloss from countless try-on videos."),
    ("cloud paint", "Glossier Cloud Paint", "Gel-cream blush that blends with fingers."),
    ("drunk elephant", "Drunk Elephant", "The colourful skincare brand behind the 'smoothie' trend."),
    ("olaplex no. 3", "Olaplex No. 3", "The bond-repair treatment for bleached and damaged hair."),
    ("k18", "K18 Leave-In Molecular Repair Mask", "Four-minute repair mask with a cult following."),
    ("glossier you", "Glossier You", "The 'your skin but better' perfume."),
    ("ordinary niacinamide", "The Ordinary Niacinamide 10% + Zinc 1%", "The cheap serum that started the ingredient-first trend."),
    ("cerave foaming", "CeraVe Foaming Facial Cleanser", "The dermatologist-favourite drugstore cleanser."),
    ("cicaplast", "La Roche-Posay Cicaplast Baume B5", "The do-everything balm for dry, irritated skin."),
    ("summer fridays lip", "Summer Fridays Lip Butter Balm", "The squeezy lip balm in every 'what's in my bag'."),
    ("fenty gloss bomb", "Fenty Beauty Gloss Bomb", "The universal gloss that flatters every skin tone."),
    ("tree hut", "Tree Hut Shea Sugar Scrub", "The sugar scrub in every 'everything shower' video."),
    ("peptide lip", "Peptide lip treatment", "Glossy peptide lip treatments that blew up with the 'clean girl' look."),
    ("medicube", "Medicube", "Korean skincare and devices all over beauty feeds."),
    ("skin1004", "SKIN1004 Centella", "The calming centella ampoule and sunscreen from Korea."),
    ("sky high", "Maybelline Lash Sensational Sky High", "The drugstore mascara that keeps topping 'best of' lists."),
    ("lash princess", "Essence Lash Princess", "The under-$6 mascara famous as a luxury dupe."),
    ("cicapair", "Dr. Jart+ Cicapair", "The green colour-correcting cream for redness."),
    ("paula's choice bha", "Paula's Choice 2% BHA Liquid Exfoliant", "The exfoliant people credit for clearer pores."),
    ("unseen sunscreen", "Supergoop! Unseen Sunscreen", "The invisible, primer-like SPF."),
    ("byoma", "BYOMA", "Budget barrier-care skincare in bright tubes."),
    ("bubble", "Bubble Skincare", "Fun, affordable skincare made for teens and up."),
    ("heartleaf", "Anua Heartleaf", "The cleansing oil and toner behind the double-cleanse craze."),
    ("nars radiant", "NARS Radiant Creamy Concealer", "The concealer makeup artists keep coming back to."),
    ("flawless filter", "Charlotte Tilbury Hollywood Flawless Filter", "The glow base that started the 'filter' category."),
]

def sname(s):
    """Store name for posts and videos: 'iHerb GBP' -> 'iHerb'."""
    return re.sub(r"\s+\(?(GBP|USD|EUR|CAD|UK|US)\)?$", "", s).strip()

def tidy(name):
    """Clean feed names for captions: stray ' , ' and empty brackets."""
    name = re.sub(r"\s+,", ",", name)
    name = re.sub(r",\s*,", ",", name)
    return re.sub(r"\s{2,}", " ", name).strip(" ,")

def store_prices(p, rg=RG):
    best = {}
    for o in (p.get("offers") or {}).get(rg, []):
        if (o.get("trust") or {}).get("check"):
            continue  # seller or price flagged by smart_prices.py
        if o.get("price") is not None and o["price"] > 0:
            s = sname(o["source"])
            best[s] = min(o["price"], best.get(s, 1e9))
    return best

def clean_gap(p):
    sp = store_prices(p)
    if len(sp) < 2:
        return None
    lo, hi = min(sp.values()), max(sp.values())
    if lo < MIN_PRICE or hi / lo > MAX_RATIO:
        return None
    return {"p": p, "lo": lo, "hi": hi, "save": hi - lo, "pct": (hi - lo) / hi * 100,
            "cheap": min(sp, key=sp.get), "dear": max(sp, key=sp.get), "stores": sp}

def pct(v):
    return f"{v:.0f}%"

def usd(v):
    return f"${v:,.2f}"

def build_index(x, rows):
    e, bs = x.e, x.bs
    if len(rows) < 50:
        return None
    month = date.today().strftime("%B %Y")
    n = len(rows)
    med = statistics.median(r["pct"] for r in rows)
    avg_save = statistics.mean(r["save"] for r in rows)
    big = sum(1 for r in rows if r["pct"] >= 20) / n * 100
    wins = {}
    for r in rows:
        wins[r["cheap"]] = wins.get(r["cheap"], 0) + 1
    win_rows = "".join(f"<tr><td>{e(s)}</td><td>{c:,}</td><td>{pct(c / n * 100)}</td></tr>" for s, c in sorted(wins.items(), key=lambda t: -t[1]))
    bycat = {}
    for r in rows:
        bycat.setdefault(r["p"].get("cat"), []).append(r)
    cat_rows = "".join(
        f"<tr><td>{e(bs.CATS.get(c, c))}</td><td>{len(v):,}</td><td>{pct(statistics.median(z['pct'] for z in v))}</td><td>{usd(statistics.mean(z['save'] for z in v))}</td></tr>"
        for c, v in sorted(bycat.items(), key=lambda t: -statistics.median(z["pct"] for z in t[1])) if c in bs.CATS and len(v) >= 20)
    bybrand = {}
    for r in rows:
        bybrand.setdefault(r["p"]["brand"], []).append(r)
    brands = sorted(((b, v) for b, v in bybrand.items() if len(v) >= 8), key=lambda t: -statistics.median(z["pct"] for z in t[1]))[:15]
    def blink(b):
        u = "/b/" + (re.sub(r"[^a-z0-9]+", "-", b.lower()).strip("-") or "x") + ".html"
        return f'<a href="{u}">{e(b)}</a>' if os.path.exists("dist" + u) else e(b)
    brand_rows = "".join(f"<tr><td>{blink(b)}</td><td>{len(v)}</td><td>{pct(statistics.median(z['pct'] for z in v))}</td></tr>" for b, v in brands)
    # examples: well-known products (ranked best sellers first), one per brand, biggest saving
    known = sorted(rows, key=lambda r: (0 if r["p"].get("rank") else 1, -r["save"]))
    seen, ex = set(), []
    for r in known:
        b = r["p"]["brand"].lower()
        c = r["p"].get("cat")
        if b in seen or not x.english(r["p"]) or sum(1 for z in ex if z["p"].get("cat") == c) >= 3:
            continue  # max 3 per category, so the examples aren't all perfume
        seen.add(b); ex.append(r)
        if len(ex) >= 12:
            break
    ex_tiles = x.grid(x.tile(r["p"], f'<span class="xbrand" style="color:#0a7d3c">Up to {pct(r["pct"])} apart: {e(usd(r["lo"]))} at {e(r["cheap"])} vs {e(usd(r["hi"]))} at {e(r["dear"])}</span>', only="US") for r in ex)

    # CSV download
    os.makedirs("dist/data", exist_ok=True)
    with open("dist/data/beauty-price-index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["product", "brand", "category", "cheapest_store", "cheapest_usd", "dearest_store", "dearest_usd", "gap_percent", "product_page"])
        for r in sorted(rows, key=lambda r: -r["pct"]):
            p = r["p"]
            w.writerow([p["name"], p["brand"], bs.CATS.get(p.get("cat"), ""), r["cheap"], f'{r["lo"]:.2f}', r["dear"], f'{r["hi"]:.2f}', f'{r["pct"]:.1f}', f'{bs.SITE}/p/{p["id"]}.html'])

    url = f"{bs.SITE}/beauty-price-index.html"
    cite = f'Source: <a href="{url}">Butyfy Beauty Price Index</a>, {month}'
    th = 'style="text-align:left;padding:6px 10px;border-bottom:1px solid #ddd"'
    tbl = lambda head, body: (f'<div style="overflow-x:auto"><table style="border-collapse:collapse;width:100%;font-size:15px;margin:10px 0 22px">'
                              f'<thead><tr>{"".join(f"<th {th}>{h}</th>" for h in head)}</tr></thead><tbody>{body}</tbody></table></div>')
    stat = lambda big_txt, small: f'<div style="flex:1 1 180px;background:#fff4f7;border-radius:14px;padding:16px"><div class="display" style="font-size:34px">{big_txt}</div><div class="sub" style="margin:4px 0 0;font-size:14px">{small}</div></div>'
    body = (
        f'<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Beauty Price Index: the same product, different prices</h1>'
        f'<p class="sub">How much does the exact same beauty product cost at different US stores? We checked today&rsquo;s prices for '
        f'{n:,} products sold by more than one store. Data: {month}, refreshed daily.</p>'
        '<div style="display:flex;flex-wrap:wrap;gap:12px;margin:18px 0 26px">'
        + stat(pct(med), "median price gap between the cheapest and the dearest store")
        + stat(usd(avg_save), "average saving per product by buying at the cheapest store")
        + stat(pct(big), "of products are at least 20% cheaper at one store than another")
        + stat(f"{n:,}", "products compared today")
        + '</div>'
        '<h2 class="display" style="font-size:24px">Which store is cheapest most often?</h2>'
        + tbl(["Store", "Cheapest for", "Share"], win_rows)
        + '<h2 class="display" style="font-size:24px">Price gaps by category</h2>'
        + tbl(["Category", "Products", "Median gap", "Average saving"], cat_rows)
        + ('<h2 class="display" style="font-size:24px">Brands where comparing pays off most</h2><p class="sub" style="font-size:15px">Brands with 8+ products sold at more than one store, by median price gap.</p>'
           + tbl(["Brand", "Products", "Median gap"], brand_rows) if brand_rows else "")
        + '<h2 class="display" style="font-size:24px">Popular products with the biggest gaps today</h2>'
        + ex_tiles
        + '<h2 class="display" style="font-size:24px;margin-top:28px">How we measure it</h2>'
        '<p>For every product we take the lowest current price at each store in the United States. The gap is the difference between the cheapest '
        f'and the dearest store, as a share of the dearer price. To keep it fair we leave out prices under $3 and cases where one store is more than '
        f'{MAX_RATIO:g}x another (usually a different size, a bundle or an odd listing). Marketplace prices can come from individual sellers, so always check '
        'the seller rating. Prices change during the day.</p>'
        '<h2 class="display" style="font-size:24px">Use this data</h2>'
        '<p>Journalists, bloggers and researchers are welcome to quote these numbers. Please link back to this page. '
        f'<a href="/data/beauty-price-index.csv" download>Download the full table (CSV)</a>.</p>'
        f'<p style="background:#f6f6f6;border-radius:10px;padding:12px;font-family:monospace;font-size:13px;word-break:break-all">{e(cite)}</p>'
        '<p class="sub" style="font-size:15px">Questions about the data? See <a href="/how-it-works.html">how Butyfy works</a>, or browse '
        '<a href="/price-drops.html">today&rsquo;s price drops</a>.</p>')
    ld = [x.crumbs("Beauty Price Index", "/beauty-price-index.html"),
          {"@context": "https://schema.org", "@type": "Dataset", "name": "Butyfy Beauty Price Index",
           "description": f"Daily comparison of current US prices for {n:,} beauty products sold by more than one store: cheapest store, dearest store and price gap.",
           "url": url, "creator": {"@type": "Organization", "name": "Butyfy", "url": bs.SITE},
           "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
           "temporalCoverage": date.today().isoformat(), "spatialCoverage": "United States",
           "keywords": ["beauty prices", "skincare prices", "price comparison", "Walmart", "eBay", "cosmetics"],
           "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{bs.SITE}/data/beauty-price-index.csv"}]}]
    x.page("/beauty-price-index.html", f"Beauty Price Index {month}: same product, up to {pct(max(r['pct'] for r in rows))} apart | Butyfy",
           f"We compared today's US prices for {n:,} beauty products. The median gap between the cheapest and dearest store is {pct(med)}. Free data, updated daily.",
           body, ld=ld, wide=True)
    return {"n": n, "med": med, "avg": avg_save, "big": big}

def match(x, words):
    ws = words.split()
    cands = [p for p in x.PRODS if all(w in (p["brand"] + " " + p["name"]).lower() for w in ws) and x.english(p)]
    priced = [p for p in cands if "US" in x.price_map(p)]
    pool = priced or [p for p in cands if x.any_price(p)]
    return sorted(pool, key=lambda p: (0 if p.get("image") else 1, x.RANK(p)))[0] if pool else None

def build_viral(x):
    e = x.e
    picks = []
    for words, label, why in VIRAL:
        p = match(x, words)
        if p and p["id"] not in {q[0]["id"] for q in picks}:
            picks.append((p, label, why))
    if len(picks) < 12:
        return []
    yr = date.today().year + (1 if date.today().month == 12 else 0)
    tiles = x.grid(x.tile(p, f'<span class="xname" style="color:var(--muted);font-size:13px">{e(why)}</span>') for p, _, why in picks)
    body = ('<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Viral beauty products: where they&rsquo;re cheapest today</h1>'
            '<p class="sub">The skincare, makeup and body-care products everyone on TikTok and YouTube keeps talking about, with today&rsquo;s '
            'cheapest store in your country. Hype makes prices jump, so check before you buy.</p>'
            + tiles
            + '<h2 class="display" style="font-size:24px;margin-top:28px">Why viral products cost more in some stores</h2>'
            '<p>When a product goes viral, it sells out at one store and resellers raise prices at another. The same tube can cost very different amounts '
            'on the same day. Butyfy checks several stores so you can see the real cheapest price. Marketplace sellers can be cheap, but check their rating first.</p>'
            '<p class="sub" style="font-size:15px">See how big the gaps are in our <a href="/beauty-price-index.html">Beauty Price Index</a>, or find a cheaper '
            '<a href="/guide-serum-dupes.html">dupe</a>.</p>')
    ld = [x.crumbs("Viral beauty products", "/viral-beauty-products.html"),
          {"@context": "https://schema.org", "@type": "ItemList", "name": "Viral beauty products",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f'{x.bs.SITE}/p/{p["id"]}.html', "name": label} for i, (p, label, _) in enumerate(picks)]}]
    x.page("/viral-beauty-products.html", f"TikTok viral beauty products {yr}: cheapest price today | Butyfy",
           "The viral beauty products from TikTok (Bum Bum Cream, Lip Sleeping Mask, Mighty Patch, Soft Pinch and more) with the cheapest store today.",
           body, ld=ld, wide=True)
    return picks

def posts(x, rows, picks, idx):
    """Short posts with real prices for the Bluesky bot. Each has text, link, title, description, image."""
    bs, out = x.bs, []
    tags = {"skin": "#skincare", "makeup": "#makeup", "hair": "#haircare", "frag": "#perfume", "body": "#bodycare"}
    seen = set()
    for r in sorted(rows, key=lambda r: (0 if r["p"].get("image") else 1, 0 if r["p"].get("rank") else 1, -r["save"])):
        p = r["p"]
        if p["brand"].lower() in seen or not x.english(p) or r["pct"] < 15 or r["hi"] > 120 or re.search(r"\bpack\b|\bset of\b|\blot\b|\bbundle\b|\d+\s*-?\s*(ct|count)\b", p["name"], re.I):
            continue  # multi-packs and bundles: stores often sell different counts under one name
        seen.add(p["brand"].lower())
        name = tidy(bs.sizes(p["name"]))
        name = name if len(name) <= 70 else name[:67].rsplit(" ", 1)[0] + "…"
        note = " (check the seller rating)" if r["cheap"] == "eBay" else ""
        out.append({"kind": "gap", "text": f'Same product, different price today:\n{p["brand"]} {name}\n{usd(r["lo"])} at {r["cheap"]}{note} vs {usd(r["hi"])} at {r["dear"]}\n'
                    f'{tags.get(p.get("cat"), "#beauty")} #beautydeals',
                    "url": f'{bs.SITE}/p/{p["id"]}.html', "title": f'{p["brand"]} {name}: compare prices', "desc": "Today's prices from different stores, side by side.",
                    "image": p.get("image") or "", "cat": p.get("cat", ""), "brand": p["brand"], "name": name, "stores": r["stores"]})
        if len(out) >= 40:
            break
    for p, label, why in picks:
        pm = x.price_map(p).get("US")
        if not pm:
            continue
        name = f'{p["brand"]} {bs.sizes(p["name"])}'
        name = name if len(name) <= 80 else name[:77].rsplit(" ", 1)[0] + "…"
        note = " (check the seller rating)" if pm[1] == "eBay" else ""
        lead = "Cheapest today" if len(store_prices(p)) >= 2 else "Price today"  # "cheapest" only when 2+ stores were compared
        out.append({"kind": "viral", "text": f'Viral pick: {name}\n{why}\n{lead}: {usd(pm[0])} at {pm[1]}{note}\n#TikTokMadeMeBuyIt #beauty',
                    "url": f'{bs.SITE}/p/{p["id"]}.html', "title": f"{label}: cheapest price today", "desc": why, "image": p.get("image") or "",
                    "cat": p.get("cat", ""), "brand": p["brand"], "name": bs.sizes(p["name"]), "label": label, "stores": store_prices(p) or {pm[1]: pm[0]}})
    if idx:
        out.insert(0, {"kind": "index", "text": f'We compared {idx["n"]:,} beauty products across US stores today.\nMedian price gap for the exact same product: {pct(idx["med"])}.\n'
                       f'{pct(idx["big"])} are 20%+ cheaper at one store. #beauty #skincare #data',
                       "url": f"{bs.SITE}/beauty-price-index.html", "title": "Beauty Price Index", "desc": "Same product, different prices: free data, updated daily.", "image": ""})
    out += regional_posts(x, picks)
    os.makedirs("dist/growth", exist_ok=True)
    with open("dist/growth/posts.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
    return out

# Videos for the UK and Europe (Emad 2026-12-22: "add videos targeting USA, UK, and Europe"): real prices in
# pounds / euros. "Same product, different price" when 2+ stores sell it there, otherwise a viral product or a
# best seller with today's cheapest store. Europe uses the first euro country with a price (Germany first).
REGION_SETS = {"UK": ["UK"], "EU": ["DE", "FR", "NL", "IE", "ES", "IT", "EU"]}
SYMBOL = {"US": "$", "UK": "£", "EU": "€"}
WHERE = {"US": "the US", "UK": "the UK", "EU": "Europe"}

def regional_posts(x, picks):
    bs, out = x.bs, []
    skip = re.compile(r"\bpack\b|\bset of\b|\blot\b|\bbundle\b|\d+\s*-?\s*(ct|count)\b", re.I)
    viral_ids = {p["id"]: (label, why) for p, label, why in picks}
    for reg, countries in REGION_SETS.items():
        sym = SYMBOL[reg]
        cands = []
        for p in x.PRODS:
            if not x.english(p) or skip.search(p["name"]):
                continue
            for c in countries:
                sp = store_prices(p, c)
                if not sp:
                    continue
                lo = min(sp.values())
                sp = {k: v for k, v in sp.items() if lo >= MIN_PRICE and v <= lo * MAX_RATIO}
                if sp and max(sp.values()) <= 120:
                    cands.append((p, c, sp))
                break
        gaps = [(p, c, sp) for p, c, sp in cands if len(sp) >= 2 and (max(sp.values()) - min(sp.values())) / max(sp.values()) >= 0.15]
        known = [(p, c, sp) for p, c, sp in cands if p["id"] in viral_ids or p.get("rank")]
        known.sort(key=lambda t: (0 if t[0]["id"] in viral_ids else 1, 0 if t[0].get("image") else 1, x.RANK(t[0])))
        gaps.sort(key=lambda t: (0 if t[0].get("image") else 1, 0 if t[0].get("rank") else 1, -(max(t[2].values()) - min(t[2].values()))))
        seen = set()
        for kind, pool in (("gap", gaps), ("pick", known)):
            n = 0
            for p, c, sp in pool:
                if p["brand"].lower() in seen:
                    continue
                seen.add(p["brand"].lower())
                name = tidy(bs.sizes(p["name"]))
                name = name if len(name) <= 70 else name[:67].rsplit(" ", 1)[0] + "…"
                cheap = min(sp, key=sp.get)
                note = " (check the seller rating)" if cheap == "eBay" else ""
                label, why = viral_ids.get(p["id"], (None, None))
                if kind == "gap":
                    hi = max(sp, key=sp.get)
                    text = (f'Same product, different price in {WHERE[reg]} today:\n{p["brand"]} {name}\n{sym}{sp[cheap]:,.2f} at {cheap}{note} vs '
                            f'{sym}{sp[hi]:,.2f} at {hi}\n#beautydeals #beauty{"uk" if reg == "UK" else "europe"}')
                else:
                    # No sales ranking backs these picks in the UK/Europe, so never call them "best seller" (2026-12-22).
                    head = "Viral pick" if label else ("Featured" if p["brand"] == bs.FEATURED_BRAND else "Today's pick")
                    lead = f"Cheapest in {WHERE[reg]} today" if len(sp) >= 2 else f"Price in {WHERE[reg]} today"
                    text = (f'{head}: {p["brand"]} {name}\n' + (f"{why}\n" if why else "")
                            + f'{lead}: {sym}{sp[cheap]:,.2f} at {cheap}{note}\n#beauty{"uk" if reg == "UK" else "europe"} #beautydeals')
                out.append({"kind": kind if kind == "gap" else ("viral" if label else "pick"), "region": reg, "country": c, "symbol": sym,
                            "text": text, "url": f'{bs.SITE}/p/{p["id"]}.html', "title": f'{p["brand"]} {name}: compare prices',
                            "desc": "Today's prices from different stores, side by side.", "image": p.get("image") or "",
                            "cat": p.get("cat", ""), "brand": p["brand"], "name": name, "label": label, "stores": sp,
                            "featured": p["brand"] == bs.FEATURED_BRAND})
                n += 1
                if n >= 20:
                    break
    return out

def build(x):
    rows = [g for p in x.PRODS if (g := clean_gap(p))]
    idx = build_index(x, rows)
    picks = build_viral(x)
    ps = posts(x, rows, picks, idx)
    print(f"Traffic pages: price index ({idx['n'] if idx else 0} products, median gap {pct(idx['med']) if idx else '-'}), "
          f"{len(picks)} viral products, {len(ps)} social posts ready")
