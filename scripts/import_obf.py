"""Bulk-add beauty products (US, UK, Canada and Europe) from Open Beauty Facts (open database, photos CC BY-SA).

Pages through the OBF search API for products sold in each country in OBF_COUNTRIES that have a
brand, a name and a front photo, sorts each into one of our categories by its OBF
categories and name, skips anything unclear or already listed, and appends the rest to
data/top-us-products.csv (ranked after the hand-picked best sellers). Photos and their
source page go to data/photos.json. Run in GitHub Actions: python scripts/import_obf.py
"""
import csv, json, os, re, sys, time, urllib.parse, urllib.request

UA = "Butyfy/1.0 (https://butyfy.com)"
MAX_PAGES = int(os.environ.get("OBF_PAGES", "60"))  # pages of 100 per country
# Countries to pull from (Open Beauty Facts country tags). Products are listed for every region we cover.
COUNTRIES = os.environ.get("OBF_COUNTRIES", "united-states,united-kingdom,canada,france,germany,spain,italy,belgium,netherlands,ireland,switzerland,austria,poland,sweden").split(",")
RULES = [  # (our category, regex over OBF categories + product name); first match wins
    ("frag", r"perfume|parfum|fragrance|cologne|eau-de|eau de|body-mist|body mist"),
    ("hair", r"shampoo|conditioner|hair|dry-shampoo|scalp"),
    ("makeup", r"make-up|makeup|mascara|lipstick|lip-gloss|lip gloss|foundation|concealer|eyeliner|eye-liner|eyeshadow|blush|bronzer|nail-polish|nail polish|primer|highlighter|brow"),
    ("body", r"deodorant|antiperspirant|toothpaste|mouthwash|body-wash|body wash|shower|soap|body-lotion|body lotion|hand-cream|hand cream|lip-balm|lip balm|shaving|razor|bath|body-scrub|body butter|sunscreen-body|self-tan"),
    ("skin", r"face|facial|serum|moisturi|cleanser|toner|sunscreen|spf|micellar|eye-cream|eye cream|acne|retinol|skin-care|skincare|mask|exfoliat"),
]


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def slug(s):
    s = s.lower().replace("&", "and").replace("'", "").replace("+", "plus")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:70].strip("-")


def page(n, country="united-states"):
    q = urllib.parse.urlencode({"countries_tags_en": country, "page": n, "page_size": 100, "sort_by": "unique_scans_n",
                                "fields": "code,product_name,product_name_en,brands,image_front_url,categories_tags,unique_scans_n"})
    req = urllib.request.Request("https://world.openbeautyfacts.org/api/v2/search?" + q, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("products", [])


def main():
    src = "data/top-us-products.csv"
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    fields = list(rows[0].keys())
    seen = {(norm(r["brand"]), norm(r["name"])) for r in rows}
    ids = {r["id"] for r in rows}
    counts = {}
    for r in rows:
        counts[r["cat"]] = max(counts.get(r["cat"], 0), int(r["rank"] or 0))
    photos = json.load(open("data/photos.json", encoding="utf-8")) if os.path.exists("data/photos.json") else {}
    added = {}
    done = set()  # countries with no more pages
    for country, n in ((c.strip(), n) for c in COUNTRIES for n in range(1, MAX_PAGES + 1)):
        if country in done:
            continue
        try:
            items = page(n, country)
        except Exception as ex:
            print("page", n, "failed:", ex); time.sleep(10); continue
        if not items:
            done.add(country); continue
        for it in items:
            name = (it.get("product_name_en") or it.get("product_name") or "").strip()
            brand = (it.get("brands") or "").split(",")[0].strip()
            img = it.get("image_front_url")
            if not (name and brand and img) or len(name) < 4 or len(name) > 90:
                continue
            if name.lower().startswith(brand.lower()):
                name = name[len(brand):].strip(" -–:") or name
            key = (norm(brand), norm(name))
            if key in seen:
                continue
            text = " ".join(it.get("categories_tags") or []) + " " + name.lower()
            cat = next((c for c, rx in RULES if re.search(rx, text)), None)
            if not cat:
                continue
            pid = slug(f"{brand} {name}")
            while pid in ids:
                pid += "-2"
            seen.add(key); ids.add(pid)
            counts[cat] = counts.get(cat, 0) + 1
            r = {k: "" for k in fields}
            r.update(id=pid, cat=cat, brand=brand, name=name, country={"united-kingdom": "UK", "canada": "CA", "united-states": "US"}.get(country, "EU"), rank=counts[cat])
            rows.append(r)
            photos[pid] = {"image": img, "source": f"https://world.openbeautyfacts.org/product/{it.get('code')}"}
            added[cat] = added.get(cat, 0) + 1
        print(country, "page", n, "added so far", sum(added.values()))
        time.sleep(7)  # stay well under OBF's search rate limit
    w = csv.DictWriter(open(src, "w", encoding="utf-8", newline=""), fieldnames=fields)
    w.writeheader(); w.writerows(rows)
    json.dump(dict(sorted(photos.items())), open("data/photos.json", "w", encoding="utf-8"), indent=1)
    print("added", added, "total products", len(rows))


if __name__ == "__main__":
    main()
