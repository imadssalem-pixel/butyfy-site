"""Turn the product list (data/top-us-products.csv) into listings rows with an Amazon US
search link carrying the Associates tag. No price is stored: Amazon's rules only allow prices
that come from its own API, so the site shows a "See price" button instead.

Usage: python scripts/make_amazon_links.py data/top-us-products.csv data/listings.csv
"""
import csv, os, sys, urllib.parse

TAG = os.environ.get("AMAZON_TAG", "butyfy-20")

STORES = [  # (source, search URL prefix). Plain store search links, no prices: the site shows "See price".
    ("Walmart", "https://www.walmart.com/search?q="),
    ("Target", "https://www.target.com/s?searchTerm="),
    ("Ulta", "https://www.ulta.com/search?search="),
]

def main(src, out):
    rows = list(csv.DictReader(open(src, encoding="utf-8-sig")))
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "cat", "brand", "name", "country", "source", "price", "url", "image", "rank"])
        w.writeheader()
        for r in rows:
            q = urllib.parse.quote_plus(f'{r["brand"]} {r["name"]}')
            w.writerow({"id": r["id"], "cat": r["cat"], "brand": r["brand"], "name": r["name"], "country": "US",
                        "source": "Amazon", "price": "", "url": f"https://www.amazon.com/s?k={q}&tag={TAG}", "image": "", "rank": r.get("rank", "")})
            for source, prefix in STORES:
                w.writerow({"id": r["id"], "cat": r["cat"], "brand": r["brand"], "name": r["name"], "country": "US",
                            "source": source, "price": "", "url": prefix + q, "image": "", "rank": r.get("rank", "")})
    print(f"Wrote {len(rows) * (1 + len(STORES))} rows to {out}")

if __name__ == "__main__":
    main(*sys.argv[1:3])
