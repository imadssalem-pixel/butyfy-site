"""Add eBay UK prices (GBP) to data/products.json. Runs after the store feeds, so there is a UK price to compare with.

Emad 2026-12-26: UK shoppers should see prices too. Same rules as eBay USA (new, same product, same size, one item,
at most 30% below the other stores), and stricter because nobody checks these by hand:
  * only products from our own list that already have a price from another UK store;
  * the size must be the same as the size that store sells (from the name, data/uk-prices.csv or data/uk-feed-match.csv);
    a product other than makeup without a known size is skipped;
  * sellers in the UK with 98%+ positive feedback from 1,000 or more ratings.
Results are saved in data/ebay-uk.json, so builds between the daily runs reuse them.
"""
import csv, json, os, re, time

from ebay_enrich import search, token
from match import best, odd_item, volume, same_size, wrong_version

CACHE = "data/ebay-uk.json"
MAX_RATIO = 1.3  # a listing far above the shops is an import or a rare version, no use to shoppers
RATIO = float(os.environ.get("EBAY_MIN_RATIO", "0.7"))
MULTI = re.compile(r"\b(refills?|twin|lots?|joblot|\d*\s?pcs|pieces|bundle|inspired|dupe|alternative|swatch|decant|partial|expired|unboxed|no (?:lid|pump|cap))\b|"
                   r"\d\s*[x×]\s*\d|\b[2-9]\s*[x×]\b|\b[x×]\s*[2-9]\b|\s\+\s|\b1\s*/\s*2\b|\b1\s*[-,]\s*2\b", re.I)

# Words that make it another product when our own name doesn't have them ("Hydrate Sheer", "Camo Blush Brush").
OTHER = re.compile(r"\b(baby|mild|sheer|fine|love|disco|blemish|salicylic|broken|imperfect|brush|pencil|powder|wax|palette|"
                   r"liquid|shampoo|conditioner|sky|rare|limited)\b", re.I)
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def another_product(name, title):
    """True when the title has a product word ours doesn't, or another strength (retinol 1% instead of 0.5%)."""
    if {w.lower() for w in OTHER.findall(title)} - {w.lower() for w in OTHER.findall(name)}:
        return True
    ours = {float(n) for n in PERCENT.findall(name)}
    return bool(ours) and bool({float(n) for n in PERCENT.findall(title)} - ours)


def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def uk_sizes(products):
    """{product id: text with the size the other UK stores sell}."""
    out = {p["id"]: p["name"] for p in products if volume(p["name"])}
    for r in read("data/uk-prices.csv"):
        if r.get("size"):
            out.setdefault(r["id"], r["size"])
    for r in read("data/uk-feed-match.csv"):
        if volume(r["store_product_name"]):
            out.setdefault(r["id"], r["store_product_name"])
    return out


def reference(p):
    """The cheapest price of the other UK stores, or None."""
    return min((o["price"] for o in p["offers"].get("UK", []) if o.get("source") != "eBay" and o.get("price")), default=None)


def pick(p, size, ref, items):
    """The listing that is surely our product, or None."""
    good = []
    for i in items:
        t, s = i.get("title") or "", i.get("seller") or {}
        if (i.get("price") or {}).get("currency") != "GBP" or (i.get("condition") or "").lower() != "new":
            continue
        if float(s.get("feedbackPercentage") or 0) < 98 or int(s.get("feedbackScore") or 0) < 1000:
            continue
        if not RATIO * ref <= float(i["price"]["value"]) <= MAX_RATIO * ref:
            continue
        if wrong_version(p["name"], t) or another_product(p["name"], t):
            continue
        if odd_item(p["name"], t) or (MULTI.search(t) and not MULTI.search(p["name"])):
            continue
        same = same_size(size, t, 0.045)
        if same is False or (same is None and p["cat"] != "makeup"):
            continue  # another size, or a title without a size that could be a travel size
        good.append(i)
    return best(p["brand"], re.sub(r"\d+(\.\d+)?\s*(fl\.? ?)?oz\b", "", p["name"]), good,
                lambda i: i["title"], lambda i: float(i["price"]["value"]), 0.8)


def apply(products, cache):
    n = 0
    for p in products:
        c, ref = cache.get(p["id"]) or {}, reference(p)
        if not c.get("price") or not ref or c["price"] < RATIO * ref:
            continue
        o = {"source": "eBay", "price": c["price"], "url": c["url"], "seller": c["seller"]}
        p["offers"]["UK"] = [x for x in p["offers"]["UK"] if x.get("source") != "eBay"] + [o]
        n += 1
    return n


def update(products, cache):
    """Search eBay UK for our products, the ones checked longest ago first."""
    tok = token(os.environ["EBAY_CLIENT_ID"], os.environ["EBAY_CLIENT_SECRET"])
    campaign = os.environ.get("EPN_CAMPAIGN_ID", "").strip()
    sizes = uk_sizes(products)
    todo = [p for p in products if int(p.get("rank") or 9999) < 9999 and reference(p)
            and (p["cat"] == "makeup" or p["id"] in sizes)]
    todo.sort(key=lambda p: ((cache.get(p["id"]) or {}).get("d", ""), int(p["rank"])))
    today, fails, calls = time.strftime("%Y-%m-%d"), 0, 0
    for p in todo[:int(os.environ.get("EBAY_UK_MAX_CALLS", "400"))]:
        name = re.sub(r"\d+(\.\d+)?\s*(fl\.? ?)?oz\b", "", p["name"])
        calls += 1
        try:
            items = search(tok, f'{p["brand"]} {name}'.strip(), campaign, country="GB")
        except Exception as ex:  # one failed search must not stop the build
            print("eBay UK search failed:", p["id"], ex); fails += 1
            if "429" in str(ex) or fails >= 20:
                print("Too many failures, stopping eBay UK"); break
            continue
        i = pick(p, sizes.get(p["id"]), reference(p), items)
        cache[p["id"]] = {"d": today}
        if i:
            s = i["seller"]
            cache[p["id"]].update(price=round(float(i["price"]["value"]), 2), title=i["title"],
                                  url=i.get("itemAffiliateWebUrl") or i.get("itemWebUrl"),
                                  seller={"p": float(s["feedbackPercentage"]), "n": int(s["feedbackScore"])})
        time.sleep(0.2)
    return calls


def main():
    data = json.load(open("data/products.json", encoding="utf-8"))
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    calls = 0
    if os.environ.get("EBAY_MODE") != "cache" and os.environ.get("EBAY_CLIENT_ID") and os.environ.get("EBAY_CLIENT_SECRET"):
        try:
            calls = update(data["products"], cache)
        except Exception as ex:  # keys refused: keep the saved results
            print("eBay UK skipped:", ex)
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    n = apply(data["products"], cache)
    json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"eBay UK: {n} offers ({calls} searches)")


if __name__ == "__main__":
    main()
