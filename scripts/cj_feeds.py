"""Add prices, links and photos from CJ (Commission Junction) product feeds to data/products.json.

Needs CJ_API_TOKEN: a CJ personal access token (developers.cj.com > Authentication > Personal Access
Tokens), saved as a GitHub secret. Without it this step skips. Only stores that have APPROVED Butyfy on CJ
(partnerStatus JOINED) return products, so the site grows by itself as approvals arrive.

Works like awin_feeds.py:
  * a product we already list (same brand + same name words) gets the store's price with its tracked
    CJ link, and the feed photo if it has none;
  * other beauty products become new products (up to CJ_MAX_NEW in total, CJ_STORE_NEW per store).
Prices are shown only in the store's own currency region (USD > US, GBP > UK, CAD > CA, EUR > its country).
Product text is used as-is; descriptions are not copied.
"""
import json, os, re, urllib.error, urllib.request

from awin_feeds import CUR, SKIP, add_offer, cat_of, norm, store_name

TOKEN = os.environ.get("CJ_API_TOKEN", "").strip()
CID = os.environ.get("CJ_COMPANY_ID", "8165630")       # Butyfy's CJ publisher account
PID = os.environ.get("CJ_PROPERTY_ID", "101970139")    # promotional property butyfy.com (for tracked links)
MAX_NEW = int(os.environ.get("CJ_MAX_NEW", "6000"))
STORE_NEW = int(os.environ.get("CJ_STORE_NEW", "3000"))
PAGE = 1000
EUR_COUNTRY = {"DE": "DE", "AT": "EU", "FR": "FR", "ES": "ES", "IT": "IT", "NL": "NL", "IE": "IE", "BE": "EU",
               "PT": "EU", "FI": "EU", "GR": "EU", "SK": "EU", "SI": "EU", "LV": "EU", "LT": "EU", "EE": "EU"}

FIELDS = """totalCount count
    resultList {
      advertiserId advertiserName title brand link imageLink targetCountry
      price { amount currency } salePrice { amount currency }
      linkCode(pid: "%s") { clickUrl }
      ... on Shopping { availability productType googleProductCategory { name } }
    }"""
LIMIT = 10000  # CJ refuses offset + limit over 10,000, so big catalogues are read one store at a time
# Multi-packs and sets ("(4ea) Set", "Double", "[DEAL]") are not the single product people compare.
PACK = re.compile(r"\(\s*\d+\s*ea\s*\)|\[deal\]|\bdouble\b|\b\d+\s*(pcs|pack|pk)\b|\bset\b|\bbundle\b|\btrio\b|\bduo\b", re.I)


def ask(offset, extra=""):
    q = '{ products(companyId: "%s", partnerStatus: JOINED, limit: %d, offset: %d%s) { %s } }' % (
        CID, PAGE, offset, extra, FIELDS % PID)
    body = json.dumps({"query": q}).encode()
    req = urllib.request.Request("https://ads.api.cj.com/query", data=body, method="POST", headers={
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": "butyfy-feeds/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            out = json.load(r)
    except urllib.error.HTTPError as ex:  # CJ explains a bad query in the body
        raise RuntimeError(f"HTTP {ex.code}: {ex.read()[:1500].decode('utf-8', 'replace')}")
    if out.get("errors"):
        raise RuntimeError("; ".join(e.get("message", "?") for e in out["errors"])[:500])
    return out["data"]["products"]


def fetch(extra=""):
    """All rows for one filter, up to CJ's 10,000; returns (rows, totalCount)."""
    rows, total, offset = [], None, 0
    while (total is None or offset < total) and offset < LIMIT:
        page = ask(offset, extra)
        total = page.get("totalCount") or 0
        got = page.get("resultList") or []
        if not got:
            break
        rows += got; offset += len(got)
    return rows, total or 0


def all_rows():
    """Every approved store's products: one pass, then store by store when a pass hits the 10,000 cap."""
    rows, total = fetch()
    print(f"CJ: {total} products from approved stores")
    if total <= len(rows):
        return rows
    done, out = set(), []
    while True:
        for a in sorted({str(r.get("advertiserId")) for r in rows} - done - {"None"}):
            got, n = fetch(f', partnerIds: ["{a}"]')
            if n > len(got):  # still too big: one currency (= one of our regions) at a time
                got = []
                for cur in ("USD", "GBP", "CAD", "EUR"):
                    part, m = fetch(f', partnerIds: ["{a}"], currency: "{cur}"')
                    got += part
                    print(f"  CJ store {a} {cur}: {len(part)} of {m} products read")
            print(f"  CJ store {a}: {len(got)} of {n} products read")
            out += got; done.add(a)
        rest = ", ".join(f'"{a}"' for a in sorted(done))
        rows, total = fetch(f", excludePartnerIds: [{rest}]")
        if not rows:
            return out
        if total <= len(rows):
            return out + rows


def region_of(cur, country):
    cur, country = (cur or "").upper(), (country or "").upper()
    if cur == "EUR":
        return EUR_COUNTRY.get(country, "EU")
    return {"USD": "US", "GBP": "UK", "CAD": "CA"}.get(cur)


def money(m):
    try:
        return round(float((m or {}).get("amount") or 0), 2), (m or {}).get("currency")
    except (TypeError, ValueError):
        return 0, None


def main():
    if not TOKEN:
        print("No CJ_API_TOKEN set, skipping CJ feeds"); return
    data = json.load(open("data/products.json", encoding="utf-8"))
    by_key = {}
    for p in data["products"]:
        by_key.setdefault(norm(p["brand"]) + "|" + norm(p["name"]), p)
    new, matched, photos, per_store, store_new = {}, 0, 0, {}, {}
    try:
        rows = all_rows()
    except Exception as ex:
        print("CJ product request failed:", ex); rows = []
    for r in rows:
        name, brand = (r.get("title") or "").strip(), (r.get("brand") or "").strip()
        url = ((r.get("linkCode") or {}).get("clickUrl")) or ""
        price, cur = money(r.get("salePrice"))
        was, _ = money(r.get("price"))
        if not price:
            price, cur = was, money(r.get("price"))[1]
        rg = region_of(cur, r.get("targetCountry"))
        ptype = r.get("productType") or ""
        cat_text = ((r.get("googleProductCategory") or {}).get("name") or "") + " " + (" ".join(map(str, ptype)) if isinstance(ptype, list) else str(ptype))
        if (not (name and brand and price > 0 and url and rg) or PACK.search(name) or CUR[rg] != (cur or "").upper()
                or str(r.get("availability") or "").lower().replace("_", " ").startswith("out") or SKIP.search(name + " " + cat_text)):
            continue
        src = store_name(re.sub(r"\s*(affiliate program|affiliate)\s*$", "", r.get("advertiserName") or "", flags=re.I))
        offer = {"source": src, "price": price, "url": url}
        if was > price:
            offer["was"] = was
        nm = re.sub(r"^" + re.escape(brand) + r"\s*[-:]?\s*", "", name, flags=re.I) or name
        k = norm(brand) + "|" + norm(nm)
        p = by_key.get(k)
        if p is None:
            if len(new) >= MAX_NEW or store_new.get(src, 0) >= STORE_NEW:
                continue
            c = cat_of(cat_text, name)
            if not c:
                continue
            pid = re.sub(r"[^a-z0-9]+", "-", f"{brand} {nm}".lower()).strip("-")[:90]
            if pid in new:
                continue
            p = {"id": pid, "cat": c, "brand": brand, "name": nm, "image": None, "offers": {}, "rank": 9999}
            by_key[k] = p; new[pid] = p; store_new[src] = store_new.get(src, 0) + 1
        else:
            matched += 1
        per_store[f"{src} ({rg})"] = per_store.get(f"{src} ({rg})", 0) + 1
        if add_offer(p, rg, offer) and r.get("imageLink") and not p.get("image"):
            p["image"] = r["imageLink"]; photos += 1
    for name, cnt in sorted(per_store.items(), key=lambda kv: -kv[1]):
        print(f"  CJ store: {name}: {cnt} products used")
    ids = {p["id"] for p in data["products"]}
    data["products"].extend(p for pid, p in new.items() if pid not in ids)
    json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"CJ: {matched} offers on existing products, {len(new)} new products, {photos} photos")


if __name__ == "__main__":
    main()
