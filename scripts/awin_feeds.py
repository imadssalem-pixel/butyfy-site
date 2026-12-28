"""Add prices, links and photos from Awin product feeds to data/products.json.

Needs AWIN_FEED_KEY: the API key from Awin › Toolbox › Create-a-Feed (a GitHub secret).
Only stores Butyfy has JOINED on Awin have feeds; others are skipped until they approve.

For each joined feed in a region we show (UK, EU, US, CA):
  * a product we already list (same brand + same name words) gets a priced offer from that store
    with the store's tracked Awin link, and the feed photo if it has none;
  * UK stores name and size products differently ("Hydrating Cleanser (473ml)" is our "Hydrating Facial
    Cleanser 16 oz"): data/uk-feed-match.csv holds the matches checked by hand (our id, store, the store's
    product name), and match.surely_same finds the ones that are certain. Both get the store's daily price;
  * other beauty products become new products (up to AWIN_MAX_NEW in total), so the
    site grows with every store that approves us.
Product text from feeds (names, brands, categories) is used as-is; descriptions are not copied.
"""
import csv, gzip, io, json, os, re, sys, urllib.request

from match import brand_key, surely_same

KEY = os.environ.get("AWIN_FEED_KEY", "").strip()
_m = re.search(r"[0-9a-fA-F]{32}", KEY)  # accept the bare key or the whole feed-list link
KEY = _m.group(0) if _m else KEY
PUB = os.environ.get("AWIN_PUBLISHER_ID", "3178907")
MAX_NEW = int(os.environ.get("AWIN_MAX_NEW", "50000"))
MAX_PER_FEED = int(os.environ.get("AWIN_MAX_PER_FEED", "20000"))
# New products from one store that sells (almost) only its own label, e.g. a wig maker with 12,000 colour/length
# variants (2026-12-28): those filled 40,000 of the 50,000 places, so retailers that sell many brands
# (Stylevana, iHerb, Perfumeria Comas) were cut off. Own-label stores now get at most this many new products
# and come after the many-brand retailers; their offers on products we already list are not capped.
OWN_LABEL_NEW = int(os.environ.get("AWIN_OWN_LABEL_NEW", "2500"))
MANY_BRANDS = 15  # a feed with at least this many brands counts as a retailer
COLS = "aw_deep_link,product_name,brand_name,search_price,currency,merchant_name,merchant_image_url,aw_image_url,ean,category_name,merchant_category,in_stock,rrp_price"
# Awin primary region -> Butyfy region, and the currency the region shows
REGION = {"GB": "UK", "UK": "UK", "US": "US", "CA": "CA", "DE": "DE", "FR": "FR", "ES": "ES", "IT": "IT", "NL": "NL", "IE": "IE",
          **{c: "EU" for c in "AT BE PT FI LU GR SK SI LV LT EE MT CY".split()}}
CUR = {"UK": "GBP", "US": "USD", "CA": "CAD", **{r: "EUR" for r in ("DE", "FR", "ES", "IT", "NL", "IE", "EU")}}
CATS = [("frag", r"fragrance|perfume|parfum|eau de|cologne|aftershave"),
        ("hair", r"hair|shampoo|conditioner|styling"),
        ("makeup", r"make-?up|mascara|lipstick|lip gloss|foundation|concealer|eyeshadow|eyeliner|blush|bronzer|primer|brow|nail"),
        ("body", r"body|bath|shower|deodorant|hand cream|sun ?care|suncream|spf|tanning"),
        ("skin", r"skin|face|serum|moistur|cleanser|toner|mask|eye cream|retinol|cream"),
        ("acc", r"brush|sponge|tool|accessor|mirror|tweezer")]
NOT_BEAUTY = re.compile(r"simbye|esim", re.I)  # joined stores that don't sell beauty products
SKIP = re.compile(r"supplement|vitamin|protein|gift card|voucher|cbd|condom|lubric|hand sanitiser|hand sanitizer|mouth protection|mystery box", re.I)
# Stores that sell one product under many feed "brands" (sub-lines and promo copies such as
# "skinChemists VIP", "... Professional VIP BF"): show them as one brand, so the
# one-per-brand and 3-brands-apart rules work, and merge the promo copies into one product.
BRAND_FAMILY = [(re.compile(r"^skin ?chemists?\b", re.I), "skinChemists")]
PROMO_TAG = re.compile(r"(\s*[-(]?\s*\bvip ?(x|bf)?\)?)+\s*$", re.I)  # packs/twins stay separate products

def norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", (s or "").lower()))

def store_name(m):
    m = re.sub(r"\s*[\(\[].*?[\)\]]", "", m or "")
    m = re.sub(r"\s+(UK|US|USA|CA|FR|DE|DACH|NL|IE|IT|ES|PL|PT|EU|EUROPE.*|International|Global|Rest of Europe|GBP|USD|EUR)$", "", m.strip(), flags=re.I)
    return m.title() if m.isupper() else m

def cat_of(*texts):
    t = " ".join(texts).lower()
    for c, rx in CATS:
        if re.search(rx, t):
            return c
    return None

def google_to_awin(r):
    """Awin serves some feeds in Google Shopping format; map those columns to Awin's names."""
    if "title" not in r and "link" not in r:
        return r
    price = (r.get("sale_price") or r.get("price") or "").split()
    was = (r.get("price") or "").split() if r.get("sale_price") else []
    return {"product_name": r.get("title"), "brand_name": r.get("brand"), "aw_deep_link": r.get("link"),
            "search_price": price[0] if price else "", "currency": price[1] if len(price) > 1 else "",
            "merchant_image_url": r.get("image_link"), "category_name": r.get("google_product_category") or "",
            "merchant_category": r.get("product_type") or "", "merchant_name": r.get("merchant_name") or "",
            "in_stock": "0" if (r.get("availability") or "").lower().startswith("out") else "1", "ean": r.get("gtin"),
            "rrp_price": was[0] if was else ""}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "butyfy-feeds/1.0"}), timeout=120) as r:
        data = r.read()
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data

def uk_matches(products):
    """(hand-checked {(store, product name): [our products]}, {brand: [our products]} for the certain matches)."""
    by_id = {p["id"]: p for p in products}
    hand, by_brand = {}, {}
    try:
        with open("data/uk-feed-match.csv", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["id"] in by_id:
                    hand.setdefault((r["store"].lower(), norm(r["store_product_name"])), []).append(by_id[r["id"]])
    except OSError:
        pass
    for p in products:
        by_brand.setdefault(brand_key(p["brand"]), []).append(p)
    return hand, by_brand

def add_offer(p, rg, offer):
    """Add the store's offer; False when the same store already has this product as cheap or cheaper."""
    lst = p["offers"].setdefault(rg, [])
    old = [o for o in lst if o.get("source") == offer["source"]]
    if old and old[0].get("price") is not None and old[0]["price"] <= offer["price"]:
        return False
    p["offers"][rg] = [o for o in lst if o.get("source") != offer["source"]] + [offer]
    return True

def main():
    if not KEY:
        print("No AWIN_FEED_KEY set, skipping Awin feeds"); return
    print(f"Awin key: {len(KEY)} characters, looks {'ok' if _m else 'WRONG (expected a 32-character code)'}")
    feeds = None
    for lu in (f"https://ui.awin.com/productdata-darwin-download/publisher/{PUB}/{KEY}/1/feedList",
               f"https://productdata.awin.com/datafeed/list/apikey/{KEY}"):
        try:
            feeds = list(csv.DictReader(io.StringIO(get(lu).decode("utf-8-sig", "replace"))))
            break
        except Exception as ex:
            print("Awin feed list failed:", lu.split(KEY)[0], ex)
    if feeds is None:
        return
    if feeds:
        print("Feed list columns:", list(feeds[0]))
    joined = [f for f in feeds if (f.get("Membership Status") or "").lower() in ("active", "joined")
              and REGION.get((f.get("Primary Region") or "").upper())]
    print(f"Awin: {len(feeds)} feeds listed, {len(joined)} joined in our regions")
    data = json.load(open("data/products.json", encoding="utf-8"))
    by_key = {}
    for p in data["products"]:
        by_key.setdefault(norm(p["brand"]) + "|" + norm(p["name"]), p)
    hand, by_brand = uk_matches(data["products"])
    new, matched, added_new, photos, uk_added = {}, 0, 0, 0, set()
    per_store = {}
    joined = [f for f in joined if not NOT_BEAUTY.search(f.get("Advertiser Name") or "")]
    texts = []
    for f in joined:
        url = (f.get("URL") or f.get("Url") or "").strip()
        if "/columns/" in url:  # ask for the columns we use
            url = re.sub(r"/columns/[^/]*/", f"/columns/{COLS}/", url)
        if not url.startswith("http"):  # sftp links (ShareASale-hosted feeds): use Awin's own download
            url = (f"https://productdata.awin.com/datafeed/download/apikey/{KEY}/fid/{f['Feed ID']}"
                   f"/format/csv/delimiter/%2C/compression/gzip/columns/{COLS}/")
        try:
            texts.append((f, get(url).decode("utf-8-sig", "replace")))
        except Exception as ex:
            print("feed failed:", f.get("Advertiser Name"), ex)
    # Smallest feeds first (2026-12-23): two big stores used to fill the whole AWIN_MAX_NEW allowance,
    # so newly joined stores added no products at all. Small stores now always fit; big ones fill the rest.
    # Since 2026-12-28 many-brand retailers go before own-label stores (see OWN_LABEL_NEW).
    def brands_in(txt):
        first = txt.split("\n", 1)[0]
        rows = csv.DictReader(io.StringIO(txt), delimiter="\t" if first.count("\t") > first.count(",") else ",")
        return len({norm(r.get("brand_name") or r.get("brand")) for r in rows} - {""})
    nbrands = {id(t): brands_in(t) for _, t in texts}
    texts.sort(key=lambda ft: (nbrands[id(ft[1])] < MANY_BRANDS, ft[1].count("\n")))
    for f, txt in texts:
        own_label = nbrands[id(txt)] < MANY_BRANDS
        store_new = 0
        print(f"  Awin feed: {f.get('Advertiser Name')}: {max(txt.count(chr(10)) - 1, 0)} rows, "
              f"{nbrands[id(txt)]} brands{' (own label: new products capped)' if own_label else ''}")
        rg = REGION[(f["Primary Region"] or "").upper()]
        first = txt.split("\n", 1)[0]
        rows = csv.DictReader(io.StringIO(txt), delimiter="\t" if first.count("\t") > first.count(",") else ",")
        n = 0
        for r in map(google_to_awin, rows):
            if n >= MAX_PER_FEED:
                break
            if (r.get("currency") or r.get("search_price_currency") or CUR[rg]).upper() != CUR[rg] or r.get("in_stock") in ("0", "no", "false"):
                continue
            name, brand = (r.get("product_name") or "").strip(), (r.get("brand_name") or "").strip()
            try:
                price = round(float(r.get("search_price") or 0), 2)
            except ValueError:
                continue
            if not (name and brand and price > 0 and r.get("aw_deep_link")) or SKIP.search(name + " " + (r.get("category_name") or "")):
                continue
            n += 1
            src = store_name(r.get("merchant_name") or f.get("Advertiser Name"))
            offer = {"source": src, "price": price, "url": r["aw_deep_link"]}
            try:  # the store's "was"/RRP price, checked later by the fake-discount detector
                was = round(float(r.get("rrp_price") or 0), 2)
                if was > price:
                    offer["was"] = was
            except ValueError:
                pass
            img = r.get("merchant_image_url") or r.get("aw_image_url") or None
            for rx, fam in BRAND_FAMILY:
                if rx.search(brand):
                    name = re.sub(r"^\s*(skin ?chemists?( laboratories)?|sc)\s+", "", re.sub(r"^" + re.escape(brand) + r"\s*[-:]?\s*", "", name, flags=re.I), flags=re.I)
                    name = PROMO_TAG.sub("", name).strip() or name
                    # keep a real product range ("Youth Series"); drop storefront labels (VIP, Professional, London, Collective)
                    line = re.sub(r"\b(vip ?(x|bf)?|professional|london|collective)\b", "", rx.sub("", brand), flags=re.I).strip()
                    if line and not name.lower().startswith(line.lower()):
                        name = f"{line} {name}"
                    brand = fam
            nm = re.sub(r"^" + re.escape(brand) + r"\s*[-:]?\s*", "", name, flags=re.I) or name
            k = norm(brand) + "|" + norm(nm)
            p = by_key.get(k)
            if rg == "UK":
                same = hand.get((src.lower(), norm(name)), []) + [
                    q for q in by_brand.get(brand_key(brand), []) if surely_same(q["brand"], q["name"], name)]
                for q in same:
                    if q is not p and add_offer(q, rg, dict(offer)):
                        uk_added.add((q["id"], src))
            if p is None:
                if added_new >= MAX_NEW or (own_label and store_new >= OWN_LABEL_NEW):
                    continue
                c = cat_of(r.get("category_name") or "", r.get("merchant_category") or "", name)
                if not c:
                    continue
                pid = re.sub(r"[^a-z0-9]+", "-", f"{brand} {nm}".lower()).strip("-")[:90]
                p = {"id": pid, "cat": c, "brand": brand, "name": nm, "image": None, "offers": {}, "rank": 9999}
                by_key[k] = p; new[pid] = p; added_new += 1; store_new += 1
            else:
                matched += 1
            sk = f"{f.get('Advertiser Name')} ({rg})"
            per_store[sk] = per_store.get(sk, 0) + 1
            if not add_offer(p, rg, offer):  # same store listed it twice (promo copy): keep the cheaper
                continue
            if img and not p.get("image"):
                p["image"] = img; photos += 1
    for name, cnt in sorted(per_store.items(), key=lambda kv: -kv[1]):
        print(f"  Awin store: {name}: {cnt} products used")
    ids = {p["id"] for p in data["products"]}
    data["products"].extend(p for pid, p in new.items() if pid not in ids)
    json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Awin: {matched} offers on existing products, {added_new} new products, {photos} photos, "
          f"{len(uk_added)} UK prices on our own products")

if __name__ == "__main__":
    main()
