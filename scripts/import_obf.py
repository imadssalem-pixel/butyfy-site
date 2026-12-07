"""Bulk-add beauty products (US, UK, Canada and Europe) from Open Beauty Facts (open database, photos CC BY-SA).

Pages through the OBF search API for products sold in each country in OBF_COUNTRIES that have a
brand, a name and a front photo, sorts each into one of our categories by its OBF
categories and name, skips anything unclear or already listed, and appends the rest to
data/top-us-products.csv (ranked after the hand-picked best sellers). Photos and their
source page go to data/photos.json. Run in GitHub Actions: python scripts/import_obf.py

OBF_MODE=brands fills every brand already on the site up to OBF_PER_BRAND products (default 50)
by searching OBF per brand. Brands with fewer products in OBF get as many as exist.
"""
import csv, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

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


def search(params):
    q = urllib.parse.urlencode(dict(params, page_size=100, sort_by="unique_scans_n",
                                    fields="code,product_name,product_name_en,brands,image_front_url,categories_tags,unique_scans_n"))
    req = urllib.request.Request("https://world.openbeautyfacts.org/api/v2/search?" + q, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("products", [])


def brand_tag(b):
    b = unicodedata.normalize("NFKD", b).encode("ascii", "ignore").decode().lower().replace("&", "-")
    return re.sub(r"[^a-z0-9]+", "-", b).strip("-")


def main():
    src = "data/top-us-products.csv"
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    fields = list(rows[0].keys())
    seen = {(norm(r["brand"]), norm(r["name"])) for r in rows}
    ids = {r["id"] for r in rows}
    counts, per_brand = {}, {}
    for r in rows:
        counts[r["cat"]] = max(counts.get(r["cat"], 0), int(r["rank"] or 0))
        per_brand[r["brand"]] = per_brand.get(r["brand"], 0) + 1
    photos = json.load(open("data/photos.json", encoding="utf-8")) if os.path.exists("data/photos.json") else {}
    added = {}

    def add(it, region, brand=None):
        name = (it.get("product_name_en") or it.get("product_name") or "").strip()
        obf_brand = (it.get("brands") or "").split(",")[0].strip()
        brand = brand or obf_brand
        img = it.get("image_front_url")
        if not (name and brand and img) or len(name) < 4 or len(name) > 90:
            return False
        for b in (brand, obf_brand):
            if b and name.lower().startswith(b.lower()):
                name = name[len(b):].strip(" -–:") or name
        key = (norm(brand), norm(name))
        if key in seen:
            return False
        text = " ".join(it.get("categories_tags") or []) + " " + name.lower()
        cat = next((c for c, rx in RULES if re.search(rx, text)), None)
        if not cat:
            return False
        pid = slug(f"{brand} {name}")
        while pid in ids:
            pid += "-2"
        seen.add(key); ids.add(pid)
        counts[cat] = counts.get(cat, 0) + 1
        per_brand[brand] = per_brand.get(brand, 0) + 1
        r = {k: "" for k in fields}
        r.update(id=pid, cat=cat, brand=brand, name=name, country=region, rank=counts[cat])
        rows.append(r)
        photos[pid] = {"image": img, "source": f"https://world.openbeautyfacts.org/product/{it.get('code')}"}
        added[cat] = added.get(cat, 0) + 1
        return True

    def fetch(params, label):
        for attempt in range(3):
            try:
                return search(params)
            except Exception as ex:
                print(label, "failed:", ex, flush=True); time.sleep(15)
        return None

    if os.environ.get("OBF_MODE") == "brands":
        target = int(os.environ.get("OBF_PER_BRAND", "50"))
        stop_at = time.time() + 60 * int(os.environ.get("OBF_MAX_MINUTES", "300"))
        wanted = [b.strip() for b in os.environ.get("OBF_BRANDS", "").split(",") if b.strip()]
        for brand in (wanted or sorted(per_brand, key=lambda b: -per_brand[b])):
            if time.time() > stop_at:
                print("Time budget reached, saving what we have; run again to continue", flush=True)
                break
            for n in range(1, 6):
                if per_brand.get(brand, 0) >= target:
                    break
                items = fetch({"brands_tags": brand_tag(brand), "page": n}, f"{brand} page {n}")
                time.sleep(6)
                if not items:
                    break
                for it in items:
                    if per_brand.get(brand, 0) >= target:
                        break
                    add(it, "US", brand)
            print(brand, per_brand.get(brand, 0), "| added so far", sum(added.values()), flush=True)
    else:
        for country in (c.strip() for c in COUNTRIES):
            region = {"united-kingdom": "UK", "canada": "CA", "united-states": "US", "egypt": "EG", "saudi-arabia": "SA",
                      "united-arab-emirates": "AE", "iraq": "IQ"}.get(country, "EU")
            for n in range(1, MAX_PAGES + 1):
                items = fetch({"countries_tags_en": country, "page": n}, f"{country} page {n}")
                if not items:
                    break
                for it in items:
                    add(it, region)
                print(country, "page", n, "added so far", sum(added.values()), flush=True)
                time.sleep(7)  # stay well under OBF's search rate limit
    w = csv.DictWriter(open(src, "w", encoding="utf-8", newline=""), fieldnames=fields)
    w.writeheader(); w.writerows(rows)
    json.dump(dict(sorted(photos.items())), open("data/photos.json", "w", encoding="utf-8"), indent=1)
    print("added", added, "total products", len(rows))


if __name__ == "__main__":
    main()
