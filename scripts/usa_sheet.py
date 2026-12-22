"""Read the "Butyfy – USA prices from Target, Ulta, Amazon" sheet and write data/usa-sheet-rows.csv.

Emad fills the yellow columns by hand (2026-12-22): Target price + link, Ulta price + link, and the
Amazon SiteStripe link (no Amazon price: Associates rules allow Amazon prices only from Amazon's API).
This script turns each filled cell into a normal listings row (id, cat, brand, name, country, source,
price, url), which update_listings.py merges last, so a typed price replaces the plain search link.
"NO" in a link cell hides that store's button for the product.

Usage: python scripts/usa_sheet.py [CSV URL or path]   (default: $USA_PRICES_CSV_URL)
If the sheet can't be read, the saved file is kept as it is.
"""
import csv, io, json, os, re, sys, urllib.request

OUT = "data/usa-sheet-rows.csv"
LATE = "data/usa-sheet-late.json"
COLS = [("Target", "Target price", "Target link"), ("Ulta", "Ulta price", "Ulta link"), ("Amazon", None, "Amazon link")]


def col(row, start):
    for k, v in row.items():
        if (k or "").strip().lower().startswith(start.lower()):
            return (v or "").strip()
    return ""


def main():
    src = (sys.argv[1:] or [os.environ.get("USA_PRICES_CSV_URL", "")])[0]
    if not src:
        print("No USA_PRICES_CSV_URL: keeping", OUT); return
    try:
        if src.startswith("http"):
            text = urllib.request.urlopen(src, timeout=60).read().decode("utf-8-sig")
        else:
            text = open(src, encoding="utf-8-sig").read()
    except Exception as ex:
        print("USA price sheet not read:", ex); return
    base = {r["id"]: r for r in csv.DictReader(open("data/top-us-products.csv", encoding="utf-8"))}
    out, n = [], {"price": 0, "link": 0, "hidden": 0}
    for row in csv.DictReader(io.StringIO(text)):
        pid = (row.get("id") or "").strip()
        b = base.get(pid) or {"id": pid, "cat": "", "brand": "", "name": "", "_late": 1}
        for store, pcol, lcol in COLS:
            link = col(row, lcol)
            price = re.sub(r"[^0-9.]", "", col(row, pcol)) if pcol else ""
            if link.upper() == "NO":
                n["hidden"] += 1
                out.append({**{k: b[k] for k in ("id", "cat", "brand", "name")}, "country": "US", "source": store, "price": "", "url": "NO"})
                continue
            if not link.startswith("http"):
                continue  # a price without the product link can't be checked or clicked
            try:
                price = f"{float(price):.2f}" if price and 0.5 < float(price) < 2000 else ""
            except ValueError:
                price = ""
            n["price" if price else "link"] += 1
            out.append({**{k: b[k] for k in ("id", "cat", "brand", "name")}, "country": "US", "source": store, "price": price, "url": link})

    late = [r for r in out if base.get(r["id"]) is None]
    out = [r for r in out if base.get(r["id"]) is not None]
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "cat", "brand", "name", "country", "source", "price", "url"])
        w.writeheader(); w.writerows(out)
    # Products that the Walmart step adds (not in top-us-products.csv) get their sheet prices after it:
    # python scripts/usa_sheet.py apply
    json.dump([{k: r[k] for k in ("id", "source", "price", "url")} for r in late], open(LATE, "w", encoding="utf-8"))
    print(f"USA price sheet: {n['price']} prices, {n['link']} links only, {n['hidden']} hidden stores")


def apply_late():
    """Run after the Walmart step: add the sheet's Target/Ulta/Amazon rows to Walmart-added products."""
    if not os.path.exists(LATE):
        return
    rows = json.load(open(LATE, encoding="utf-8"))
    by = {}
    for r in rows:
        by.setdefault(r["id"], []).append(r)
    data = json.load(open("data/products.json", encoding="utf-8"))
    n = 0
    for p in data["products"]:
        for r in by.get(p["id"], []):
            us = [o for o in p["offers"].setdefault("US", []) if o.get("source", "").lower() != r["source"].lower()]
            if r["url"] != "NO":
                us.append({"source": r["source"], "price": float(r["price"]) if r["price"] else None, "url": r["url"]}); n += 1
            p["offers"]["US"] = us
    json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"USA price sheet: {n} store prices/links added to Walmart products")


if __name__ == "__main__":
    apply_late() if sys.argv[1:2] == ["apply"] else main()
