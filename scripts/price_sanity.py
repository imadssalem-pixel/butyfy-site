"""Drop eBay prices that are far below every other store's price for the same product.

Emad 2026-12-16: "When the prices are hugely different like this on eBay, it means it's a scam
(or not the same product): remove eBay from that product's comparison." An eBay price below
half of the cheapest other priced store is removed (the product keeps its other stores), and the
product id goes to data/ebay-suspect.json so the next live eBay run searches it again first.
Runs after every store step, before smart_prices.py.
"""
import json, os

RATIO = float(os.environ.get("EBAY_MIN_RATIO", "0.5"))


def main():
    data = json.load(open("data/products.json", encoding="utf-8"))
    suspect = {}
    for p in data["products"]:
        for rg, offers in (p.get("offers") or {}).items():
            eb = [o for o in offers if o.get("source") == "eBay" and o.get("price")]
            others = [o["price"] for o in offers if o.get("source") != "eBay" and o.get("price")]
            if not eb or not others:
                continue
            if eb[0]["price"] < RATIO * min(others):
                p["offers"][rg] = [o for o in offers if o.get("source") != "eBay"]
                suspect[p["id"]] = {"ebay": eb[0]["price"], "others_min": min(others)}
                if "ebayimg" in (p.get("image") or ""):
                    p["image"] = None; p.pop("image_large", None)  # the photo came from that listing
    json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(suspect, open("data/ebay-suspect.json", "w", encoding="utf-8"), separators=(",", ":"))
    print(f"Price check: removed {len(suspect)} eBay prices far below the other stores")


if __name__ == "__main__":
    main()
