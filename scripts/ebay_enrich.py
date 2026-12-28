"""Add eBay offers and photos to data/products.json using eBay's Browse API.

Needs EBAY_CLIENT_ID and EBAY_CLIENT_SECRET (a Production keyset from developer.ebay.com).
EPN_CAMPAIGN_ID (eBay Partner Network) makes the links earn commission; without it the
links still work but earn nothing. This script is the US marketplace; ebay_uk.py does the UK.

For each product: search eBay for new, buy-it-now listings matching brand + name, keep the
cheapest listing whose title contains the brand, and add it as an "eBay" offer with price and
link. If the product has no photo yet, use that listing's photo.
"""
import re, base64, csv, io, json, os, statistics, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://api.ebay.com"

def token(cid, secret):
    req = urllib.request.Request(f"{API}/identity/v1/oauth2/token",
        data=urllib.parse.urlencode({"grant_type": "client_credentials",
                                     "scope": "https://api.ebay.com/oauth/api_scope"}).encode(),
        headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{secret}".encode()).decode(),
                 "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]

def search(tok, q, campaign, gtin=None, country="US", limit=20):
    prm = {"limit": str(limit), "filter": "buyingOptions:{FIXED_PRICE},conditions:{NEW},"
           f"itemLocationCountry:{country},deliveryCountry:{country}"}
    if gtin:
        prm["gtin"] = gtin  # exact product match by barcode (UPC from Walmart)
    else:
        prm["q"] = q
    params = urllib.parse.urlencode(prm)
    headers = {"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": f"EBAY_{country}"}
    if campaign:
        headers["X-EBAY-C-ENDUSERCTX"] = f"affiliateCampaignId={campaign}"
    req = urllib.request.Request(f"{API}/buy/browse/v1/item_summary/search?{params}", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("itemSummaries", [])

CACHE = "data/ebay.json"  # product id -> {"price", "url", "image", "image_large"}; saved by live runs

def hidden_items():
    """eBay item numbers checked by hand: samples, lots or another product (data/ebay-hide.csv)."""
    if not os.path.exists("data/ebay-hide.csv"):
        return set()
    return {r["item"] for r in csv.DictReader(open("data/ebay-hide.csv", encoding="utf-8"))}

def item_no(url):
    m = re.search(r"/itm/(?:[^/?]+/)?(\d+)", url or "")
    return m.group(1) if m else ""

FRAGRANCE = re.compile(r"parfum|toilette|perfume|cologne|\bed[pt]\b", re.I)

def not_new_full(name, title):
    """Refurbished or expired items, and 1 to 12 ml perfume vials when our own name has no size to compare."""
    from match import volume
    if re.search(r"refurbished|expired|read exp", title or "", re.I):
        return True
    v = volume(title)
    return bool(v) and not volume(name) and bool(FRAGRANCE.search(f"{name} {title}")) and max(v) <= 12

def drop_minis(brand, name, items):
    """When our name has no size: leave out listings much smaller than the size most often sold as full size
    (the largest one that at least two sellers offer). Minis are often the cheapest and the most common."""
    from match import score, volume
    if volume(name):
        return items
    size = {id(i): max(v) for i in items if score(brand, name, i.get("title")) >= 0.6 and (v := volume(i.get("title")))}
    full = [a for a in size.values() if sum(abs(a - b) <= 0.05 * a for b in size.values()) >= 2]
    return [i for i in items if not full or id(i) not in size or size[id(i)] >= 0.4 * max(full)]

def photo_look(url):
    """(white share of the photo's edge 0..1, small grey copy). A shop photo's edge is near 1, a home photo's near 0."""
    try:
        from PIL import Image
        with urllib.request.urlopen(re.sub(r"s-l\d+\.", "s-l140.", url), timeout=10) as r:
            im = Image.open(io.BytesIO(r.read())).convert("L").resize((40, 40))
    except Exception:  # no Pillow or no photo: keep eBay's order
        return 0.0, None
    px = im.load()
    edge = [px[x, y] for x in range(40) for y in (0, 1, 38, 39)] + [px[x, y] for y in range(40) for x in (0, 1, 38, 39)]
    return sum(v > 243 for v in edge) / len(edge), list(im.resize((12, 12)).tobytes())

def best_photo(brand, name, items, chosen, before=None):
    """The cleanest photo among the listings of this same product, instead of a photo taken at home.
    Several sellers using the same picture means it is the official one, so that one goes first.
    before: the photo we already show; a clean one is kept, so photos don't change every day."""
    from match import score
    if before and photo_look(before)[0] >= 0.9:
        return before
    own = (chosen.get("image") or {}).get("imageUrl")
    same = [i["image"]["imageUrl"] for i in items if i is not chosen and (i.get("image") or {}).get("imageUrl")
            and score(brand, name, i.get("title")) >= 0.8][:8]
    urls = ([own] if own else []) + same
    if not urls:
        return None
    with ThreadPoolExecutor(8) as ex:
        clean = [(u, t) for u, (share, t) in zip(urls, ex.map(photo_look, urls)) if t and share >= 0.9]
    if not clean:
        return own or urls[0]
    alike = lambda a, b: sum(abs(x - y) for x, y in zip(a, b)) / len(a) < 8
    return max(clean, key=lambda c: sum(alike(c[1], o[1]) for o in clean))[0]

def apply(data, cache):
    hide = hidden_items()
    added = photos = 0
    for p in data["products"]:
        c = cache.get(p["id"])
        if not c or "price" not in c or item_no(c.get("url")) in hide:
            continue
        us = [o for o in p["offers"].setdefault("US", []) if o.get("source") != "eBay"]
        o = {"source": "eBay", "price": c["price"], "url": c["url"]}
        if c.get("seller"):
            o["seller"] = c["seller"]  # feedback % and count, for the seller trust signal
        if c.get("was"):
            o["was"] = c["was"]  # eBay's "was" price, checked by the fake-discount detector
        us.append(o)
        p["offers"]["US"] = us; added += 1
        if c.get("image") and not p.get("image"):
            p["image"] = c["image"]; photos += 1
            if c.get("image_large"):
                p["image_large"] = c["image_large"]
        elif c.get("image_large") and "walmartimages" not in (p.get("image") or ""):
            p["image_large"] = c["image_large"]  # Walmart's photo wins (Emad 2026-12-15)
    return added, photos

def main():
    # Push builds reuse the last live run's results, so eBay's daily search quota is only
    # spent by the scheduled (every 2 days) and manual runs.
    if os.environ.get("EBAY_MODE") == "cache":
        cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
        data = json.load(open("data/products.json", encoding="utf-8"))
        a, ph = apply(data, cache)
        json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"eBay (cached): {a} offers, {ph} photos"); return
    cid, secret = os.environ.get("EBAY_CLIENT_ID"), os.environ.get("EBAY_CLIENT_SECRET")
    if not (cid and secret):
        print("No eBay keys set, skipping"); return
    campaign = os.environ.get("EPN_CAMPAIGN_ID", "").strip()
    data = json.load(open("data/products.json", encoding="utf-8"))
    try:
        tok = token(cid, secret)
    except Exception as ex:  # bad or disabled keys must not stop the site build
        print("eBay token failed (keys wrong, or keyset disabled until eBay approves the "
              "account-deletion exemption):", ex); return
    limit = int(os.environ.get("EBAY_MAX_CALLS", "4500"))
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    # Order (2026-12-28), most popular first within each group:
    #   0 listings hidden by hand, far too cheap, or matched before the name check (no "v": 2)
    #   1 listings without a saved title (matched before the photo and sample checks); eBay-only photos first
    #   2 all others, longest ago first; never-checked products lead
    # Before this, thousands of products eBay doesn't have were searched again every day and prices weren't refreshed.
    obf = json.load(open("data/photos.json", encoding="utf-8")) if os.path.exists("data/photos.json") else {}
    def rank(p):
        try: return int(p.get("rank") or 99999)
        except (TypeError, ValueError): return 99999
    # Emad 2026-12-16: eBay prices removed as far too cheap (scripts/price_sanity.py) are searched again first.
    sus = json.load(open("data/ebay-suspect.json", encoding="utf-8")) if os.path.exists("data/ebay-suspect.json") else {}
    hide = hidden_items()
    wrong = {i for i, c in cache.items() if item_no(c.get("url")) in hide}  # look for a better listing first
    def order(p):
        c = cache.get(p["id"], {})
        if p["id"] in sus or p["id"] in wrong or ("price" in c and c.get("v") != 2):
            return 0, False, "", rank(p)
        if "price" in c and not c.get("title"):
            return 1, bool(p.get("image")) or p["id"] in obf, "", rank(p)
        return 2, False, c.get("d") or c.get("none") or "", rank(p)
    todo = sorted(data["products"], key=order)
    today = time.strftime("%Y-%m-%d")
    added = photos = calls = fails = 0
    # Time limit: a long run holds up every other site update (they queue behind it), and saving
    # progress now and then means a cancelled run keeps what it found.
    stop_at = time.time() + 60 * float(os.environ.get("EBAY_MAX_MINUTES", "45"))
    for p in todo:
        if calls >= limit:
            print(f"Stopped at {limit} searches (daily quota)"); break
        if time.time() > stop_at:
            print(f"Stopped after {os.environ.get('EBAY_MAX_MINUTES', '45')} minutes ({calls} searches); the next run continues"); break
        if calls and calls % 300 == 0:
            json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        calls += 1
        try:
            items = search(tok, f'{p["brand"]} {p["name"]}', campaign, p.get("upc"), limit=60)
            if not items and p.get("upc"):
                items = search(tok, f'{p["brand"]} {p["name"]}', campaign, limit=60); calls += 1
        except Exception as ex:  # one failed search should not stop the weekly run
            print("search failed:", p["id"], ex); fails += 1
            if "429" in str(ex) or fails >= 50:
                print("Too many failures, stopping eBay step"); break
            continue
        brand = p["brand"].lower().replace("'", "")
        good = [i for i in items if brand in i.get("title", "").lower().replace("'", "")
                and i.get("price", {}).get("currency") == "USD"
                and item_no(i.get("itemWebUrl")) not in hide]
        brand_items = good  # photos may come from any listing of this product, whatever its price
        if not good:
            cache[p["id"]] = {"none": today}  # no match: don't search it again before the others
            continue
        from match import best as best_match, multi_pack, score, wrong_match  # same product, not just the same brand (2026-12-15)
        us = p["offers"].get("US", [])
        others = [o["price"] for o in us if o.get("source") != "eBay" and o.get("price")]
        wm = [o["price"] for src in ("Walmart", "Amazon") for o in us if o.get("source") == src and o.get("price")]
        if others:  # Emad 2026-12-22: skip listings >30% below Walmart, then Amazon (else the cheapest other store)
            ref = wm[0] if wm else min(others)
            good = [i for i in good if float(i["price"]["value"]) >= 0.7 * ref]
        # Brand-new, full-size, single items only: no used/open-box, testers, samples, minis or lots.
        nm = (p["name"] + " " + (p.get("size") or "")).lower()
        pool = [i for i in brand_items if not wrong_match(nm, i.get("title")) and not multi_pack(p["brand"], nm, i.get("title"))]
        good = [i for i in good if (i.get("condition") or "New").lower().startswith("new")
                and not wrong_match(nm, i.get("title")) and not multi_pack(p["brand"], nm, i.get("title"))
                and not not_new_full(nm, i.get("title"))]
        good = drop_minis(p["brand"], p["name"], good)
        if not others:  # nothing to compare with: a listing at half the usual eBay price is a mini, a sample or a scam
            same = [float(i["price"]["value"]) for i in good if score(p["brand"], p["name"], i.get("title")) >= 0.6]
            if len(same) >= 4:
                usual = statistics.median(same)
                good = [i for i in good if float(i["price"]["value"]) >= 0.5 * usual]
        best = best_match(p["brand"], p["name"] + (" " + p["size"] if p.get("size") else ""), good, lambda i: i.get("title"), lambda i: float(i["price"]["value"]))
        if best is None:
            cache[p["id"]] = {"none": today, "v": 2}
            continue
        c = {"price": round(float(best["price"]["value"]), 2), "url": best.get("itemAffiliateWebUrl") or best.get("itemWebUrl"),
             "d": today, "title": best.get("title")}  # the title makes it easy to check the match later
        sl = best.get("seller") or {}
        if sl.get("feedbackPercentage") is not None:
            c["seller"] = {"p": float(sl["feedbackPercentage"]), "n": int(sl.get("feedbackScore") or 0)}
        orig = ((best.get("marketingPrice") or {}).get("originalPrice") or {}).get("value")
        if orig:
            c["was"] = round(float(orig), 2)
        # The seller's own photo is only shown when no other store has one: then take the cleanest.
        old = cache.get(p["id"], {})
        before = old.get("image") if old.get("title") and p["id"] not in wrong else None  # matched under today's rules
        img = (best.get("image") or {}).get("imageUrl") if p.get("image") else best_photo(p["brand"], p["name"], pool, best, before)
        if img:
            c["image"] = re.sub(r"s-l\d+\.", "s-l500.", img)  # 500px instead of eBay's small thumbnail
            c["image_large"] = re.sub(r"s-l\d+\.", "s-l1600.", img)
        c["v"] = 2
        cache[p["id"]] = c
        time.sleep(0.2)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    added, photos = apply(data, cache)
    json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"eBay: {added} offers, {photos} photos ({calls} searches)")

if __name__ == "__main__":
    main()
