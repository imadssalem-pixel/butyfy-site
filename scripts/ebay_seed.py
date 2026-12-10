"""One-off: rebuild data/ebay.json from a built site's products.json (compact format).

Used when a live eBay run finished but its results were not saved: the workflow downloads that
run's Pages artifact and passes its data/products.json here.
Usage: python scripts/ebay_seed.py path/to/products.json
"""
import json, sys

src = json.load(open(sys.argv[1], encoding="utf-8"))
cache = {}
for p in src["products"]:
    for o in (p.get("o") or {}).get("US", []):
        if isinstance(o, dict) and o.get("source") == "eBay" and o.get("price") is not None:
            c = {"price": o["price"], "url": o["url"]}
            if "ebayimg" in (p.get("image") or ""):
                c["image"] = p["image"]
            if "ebayimg" in (p.get("image_large") or ""):
                c["image_large"] = p["image_large"]
            cache[p["id"]] = c
json.dump(cache, open("data/ebay.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"Seeded data/ebay.json with {len(cache)} eBay offers")
