"""Find free, openly licensed product photos on Open Beauty Facts (CC BY-SA).

Writes data/photos.json: {product_id: {"image": url, "source": obf_page_url}}.
Only confident matches are kept (brand must match and most of the product name
must appear); anything unclear is skipped. Products already in photos.json are
not looked up again. Open Beauty Facts allows about 10 searches a minute, so
this sleeps between calls. Run: python scripts/find_photos.py
"""
import json, os, re, time, urllib.parse, urllib.request

UA = "Butyfy/1.0 (https://butyfy.com)"
STOP = {"the", "and", "with", "for", "of", "in", "oz", "fl", "ml", "g", "spf", "a", "by", "+", "&"}


def toks(s):
    s = (s or "").lower().replace("'", "")
    return {t for t in re.findall(r"[a-z0-9]+", s) if t not in STOP and not re.fullmatch(r"\d+(oz|ml|g)?", t)}


def search(q):
    url = "https://world.openbeautyfacts.org/cgi/search.pl?" + urllib.parse.urlencode(
        {"search_terms": q, "search_simple": 1, "action": "process", "json": 1, "page_size": 20,
         "fields": "code,product_name,product_name_en,brands,image_front_url"})
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("products", [])


def best_match(p, results):
    brand, want = toks(p["brand"]), toks(p["name"])
    if not want:
        return None
    best, score = None, 0.0
    for r in results:
        img = r.get("image_front_url")
        if not img or not brand <= toks(r.get("brands")):
            continue
        have = toks(r.get("product_name_en") or r.get("product_name")) - brand
        s = len(want & have) / len(want)
        if s > score:
            best, score = r, s
    return best if score >= 0.75 else None


def main():
    data = json.load(open("data/products.json", encoding="utf-8"))
    path = "data/photos.json"
    photos = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    tried = 0
    for p in data["products"]:
        if p["id"] in photos:
            continue
        tried += 1
        try:
            m = best_match(p, search(f'{p["brand"]} {p["name"]}'))
        except Exception as ex:  # skip anything that goes wrong for this product
            print("skip", p["id"], ex)
            m = None
        if m:
            photos[p["id"]] = {"image": m["image_front_url"],
                               "source": f'https://world.openbeautyfacts.org/product/{m["code"]}'}
            print("photo", p["id"])
        time.sleep(6.5)
    json.dump(dict(sorted(photos.items())), open(path, "w", encoding="utf-8"), indent=1)
    print(f"looked up {tried}, photos total {len(photos)} of {len(data['products'])}")


if __name__ == "__main__":
    main()
