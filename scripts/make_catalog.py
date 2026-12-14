"""Pinterest product catalog feed: dist/catalog/pinterest.csv

Runs in the build workflow after build_site.py. Pinterest reads the file daily (Catalogs > Data sources >
Provide a URL link). One row per product that has a real US price and a photo; the link goes to the
Butyfy product page, which lists every store. Prices are the lowest trusted US price we have.
"""
import csv
import json
import os

SITE = "https://butyfy.com"
CATS = {"skin": ("Skincare", "Health & Beauty > Personal Care > Cosmetics > Skin Care"),
        "makeup": ("Makeup", "Health & Beauty > Personal Care > Cosmetics > Makeup"),
        "hair": ("Haircare", "Health & Beauty > Personal Care > Hair Care"),
        "frag": ("Fragrance", "Health & Beauty > Personal Care > Cosmetics > Perfume & Cologne"),
        "body": ("Bodycare", "Health & Beauty > Personal Care > Cosmetics > Bath & Body"),
        "acc": ("Accessories", "Health & Beauty > Personal Care > Cosmetics > Cosmetic Tools")}


def lowest_us(p):
    best = None
    stores = set()
    for o in p.get("offers", {}).get("US", []):
        if (o.get("trust") or {}).get("check"):
            continue  # flagged seller or suspicious price: never list it
        try:
            v = float(o.get("price"))
        except (TypeError, ValueError):
            continue
        if v < 3:  # almost always a sample or mini, not the product
            continue
        stores.add(o.get("source"))
        if best is None or v < best[0]:
            best = (v, o.get("source"))
    return best, len(stores)


def main():
    if not os.path.isdir("dist"):
        print("make_catalog: no dist/, run build_site.py first")
        return
    prods = json.load(open("data/products.json", encoding="utf-8"))["products"]
    os.makedirs("dist/catalog", exist_ok=True)
    n = 0
    with open("dist/catalog/pinterest.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "title", "description", "link", "image_link", "price", "availability", "condition",
                    "brand", "product_type", "google_product_category"])
        for p in prods:
            img = p.get("image_large") or p.get("image")
            if not img or not str(img).startswith("https://"):
                continue
            best, nstores = lowest_us(p)
            if not best:
                continue
            cat, gpc = CATS.get(p.get("cat"), ("Beauty", "Health & Beauty > Personal Care > Cosmetics"))
            title = f'{p.get("brand", "")} {p["name"]}'.strip()[:500]
            desc = (f"{title}. Compare prices for {title} across stores on Butyfy and buy where it costs least. "
                    f"Lowest US price we found: ${best[0]:.2f} at {best[1]}. Prices change, check the store before you buy.")
            w.writerow([p["id"][:127], title, desc[:10000], f'{SITE}/p/{p["id"]}.html', img,
                        f"{best[0]:.2f} USD", "in stock", "new", p.get("brand", "")[:100], cat, gpc])
            n += 1
    print(f"make_catalog: {n} products in dist/catalog/pinterest.csv")


if __name__ == "__main__":
    main()
