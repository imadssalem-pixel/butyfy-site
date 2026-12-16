"""Price file for the Butyfy Chrome extension: dist/ext/v1/prices.json.

The extension downloads this one file (about once a day) and does all matching on the device,
so it never sends the pages a person visits anywhere. Only products that have a Butyfy product
page and at least one real price are included, with prices only (no store links): the extension's
box links to the Butyfy product page, where the visitor picks a store as on the normal site.

Format (short keys keep it small):
  {"v": 1, "updated": "YYYY-MM-DD", "src": [store names], "b": [brand names],
   "p": [[id, brand index, name, upc or "", {region: [[store index, price], ...]}, size like "250 ml" or ""], ...]}
Run after build_site.py: python scripts/build_extension_data.py
"""
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(__file__))
from build_site import REGIONS  # active regions only (paused Middle East regions left out)


def main():
    data = json.load(open("data/products.json", encoding="utf-8"))
    src, srci, brands, bi, out = [], {}, [], {}, []
    for p in data["products"]:
        if not os.path.exists(f'dist/p/{p["id"]}.html'):
            continue  # no product page to link to
        regs = {}
        for rg, offers in (p.get("offers") or {}).items():
            if rg not in REGIONS:
                continue
            best = {}
            for o in offers:
                pr = o.get("price")
                if pr is None or pr <= 0:
                    continue
                s = o["source"]
                if s not in best or pr < best[s]:
                    best[s] = pr
            if best:
                lst = []
                for s, pr in sorted(best.items(), key=lambda x: x[1]):
                    if s not in srci:
                        srci[s] = len(src); src.append(s)
                    lst.append([srci[s], round(pr, 2)])
                regs[rg] = lst
        if not regs:
            continue
        b = p["brand"]
        if b not in bi:
            bi[b] = len(brands); brands.append(b)
        sz = p.get("size") or {}
        size = f'{sz["v"]:g} {sz["u"]}' if sz.get("v") and sz.get("u") else ""
        out.append([p["id"], bi[b], p["name"], str(p.get("upc") or ""), regs, size])
    os.makedirs("dist/ext/v1", exist_ok=True)
    doc = {"v": 1, "updated": date.today().isoformat(), "src": src, "b": brands, "p": out}
    with open("dist/ext/v1/prices.json", "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Extension prices: {len(out)} products, {len(brands)} brands, {len(src)} stores, "
          f"{os.path.getsize('dist/ext/v1/prices.json') // 1024} KB")


if __name__ == "__main__":
    main()
