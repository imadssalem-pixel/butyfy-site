"""Hand-picked product photos (data/photo-overrides.csv) instead of eBay sellers' own pictures.

Some eBay photos are taken at home or have a price or note written on them. This only replaces an eBay
photo or fills an empty one: photos from Walmart and the store feeds stay as they are.
"""
import csv, json, os, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

LIST = "data/photo-overrides.csv"


def gone(url):
    """True only when the picture was really removed; a slow or blocked check keeps it."""
    try:
        urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=15).close()
    except urllib.error.HTTPError as ex:
        return ex.code in (404, 410)
    except Exception:
        return False
    return False


def main():
    rows = {r["id"]: r["image"] for r in csv.DictReader(open(LIST, encoding="utf-8")) if r.get("image")}
    if os.environ.get("EBAY_MODE") != "cache":  # eBay deletes old photos some time after a listing ends
        with ThreadPoolExecutor(8) as ex:
            dead = {i for i, g in zip(rows, ex.map(gone, rows.values())) if g}
        for i in sorted(dead):
            print("photo no longer online:", i)
        rows = {i: u for i, u in rows.items() if i not in dead}
    data = json.load(open("data/products.json", encoding="utf-8"))
    n = 0
    for p in data["products"]:
        new, old = rows.get(p["id"]), p.get("image") or ""
        if new and (not old or "ebayimg" in old):
            p["image"] = new
            p["image_large"] = new.replace("/s-l500.", "/s-l1600.").replace("=450&", "=1000&")
            n += 1
    json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Hand-picked photos: {n} of {len(rows)} used")


if __name__ == "__main__":
    main()
