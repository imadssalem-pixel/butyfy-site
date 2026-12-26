"""Weekly refresh: turn the Butyfy listings sheet (CSV) into data/products.json.

The sheet has one row per product, country and store:
id, cat, brand, name, country (US, UK, EU or CA), source, price, url, image
(image: a link to a photo you own or the brand approved; leave empty for a placeholder)

Set SHEET_CSV_URL to the sheet's "Publish to web" CSV link, or pass a local CSV path.
Set SAMPLE=1 while the sheet still holds sample rows, so the site shows the sample banner.
"""
import csv, io, json, os, sys, unicodedata, urllib.request
from datetime import date

def load_rows(src):
    if src.startswith("http"):
        with urllib.request.urlopen(src, timeout=60) as r:
            text = r.read().decode("utf-8-sig")
    else:
        with open(src, encoding="utf-8-sig") as f:
            text = f.read()
    return list(csv.DictReader(io.StringIO(text)))

def merged_rows(sources):
    """Rows from every source; a later source's row for the same product, country and store
    replaces an earlier one (so a hand-filled sheet price replaces the plain search link).
    Sheet rows with neither price nor url are ignored."""
    rows = {}
    for src in sources:
        for row in load_rows(src):
            if not (row.get("price") or "").strip() and not (row.get("url") or "").strip():
                continue
            key = ((row.get("id") or "").strip(), (row.get("country") or "").strip().upper(), (row.get("source") or "").strip().lower())
            if (row.get("url") or "").strip().upper() == "NO":
                rows.pop(key, None); continue  # Emad typed NO: that store doesn't sell this product
            old = rows.get(key)
            if old and not (row.get("url") or "").strip():
                row = {**row, "url": old.get("url", "")}  # price typed without a link: keep the store link
            rows[key] = row
    return list(rows.values())

REGIONS = ("US", "UK", "DE", "FR", "ES", "IT", "NL", "IE", "EU", "CA", "EG", "SA", "AE", "IQ")

NOT_AT_TARGET = "data/not-at-target.txt"

def plain(s):
    """Lower case, no accents, straight apostrophes: "Béis" and "beis" are the same brand."""
    s = unicodedata.normalize("NFKD", s.replace("\u2019", "'").strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c))

def not_at_target():
    """Brands Target doesn't sell; their products get no Target button or price."""
    try:
        with open(NOT_AT_TARGET, encoding="utf-8") as f:
            return {plain(l) for l in f if l.strip() and not l.startswith("#")}
    except OSError:
        return set()

UK_NOT_SOLD = "data/uk-not-sold.csv"

def uk_not_sold():
    """{store: brands} for UK stores that don't sell a brand; its products get no button of that store in the UK."""
    out = {}
    try:
        with open(UK_NOT_SOLD, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                out.setdefault(r["store"].strip().lower(), set()).add(plain(r["brand"]))
    except OSError:
        pass
    return out

def is_brand(brand, names):
    """The brand itself or one of its lines ("Balea" also covers "Balea Med")."""
    b = plain(brand)
    return b in names or any(b.startswith(n + " ") for n in names)

def main():
    sources = sys.argv[1:] or [os.environ.get("SHEET_CSV_URL")]
    if not all(sources):
        sys.exit("Give CSV paths or set SHEET_CSV_URL")
    products = {}
    no_target, hidden = not_at_target(), 0
    no_uk, hidden_uk = uk_not_sold(), 0
    for row in merged_rows(sources):
        pid = (row.get("id") or "").strip()
        country = (row.get("country") or "").strip().upper()
        if not pid or country not in REGIONS:
            continue
        url = (row.get("url") or "").strip()
        try:
            price = float(row["price"])
        except (KeyError, ValueError, TypeError):
            if not url:
                continue
            price = None  # no price yet: the site shows a "See price" link
        p = products.setdefault(pid, {
            "id": pid, "cat": row.get("cat", "").strip(), "brand": row.get("brand", "").strip(),
            "name": (row.get("name") or row.get("name_en") or "").strip(),
            "image": (row.get("image") or "").strip() or None,
            "offers": {r: [] for r in REGIONS},
        })
        if not p.get("image") and (row.get("image") or "").strip():
            p["image"] = row["image"].strip()
        if not p.get("rank") and (row.get("rank") or "").strip().isdigit():
            p["rank"] = int(row["rank"])  # popularity order within the category (1 = best seller)
        if row.get("source", "").strip().lower() == "target" and is_brand(p["brand"], no_target):
            hidden += 1; continue
        if country == "UK" and plain(p["brand"]) in no_uk.get(row.get("source", "").strip().lower(), ()):
            hidden_uk += 1; continue
        p["offers"][country].append({"source": row.get("source", "").strip(),
                                     "price": price if price is None or not price.is_integer() else int(price),
                                     "url": url or "#"})
    out = {"sample": os.environ.get("SAMPLE") == "1", "updated": date.today().isoformat(),
           "products": list(products.values())}
    os.makedirs("data", exist_ok=True)
    with open("data/products.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"Wrote {len(out['products'])} products, Target left out of {hidden} that it doesn't sell, "
          f"{hidden_uk} UK store buttons left out for brands the store doesn't sell")

if __name__ == "__main__":
    main()
