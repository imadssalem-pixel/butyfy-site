"""Official voucher codes and offers from Awin stores we have joined -> data/offers.json.

Uses Awin's Publisher API "promotions" endpoint (the stores' own codes, published by them in Awin):
  POST https://api.awin.com/publisher/{publisherId}/promotions
Needs AWIN_API_TOKEN (create it at https://ui.awin.com/awin-api). This is not the product-feed key.
Without the token the script keeps the previous file (or writes an empty one) and the build goes on.

Also reads data/coupons-manual.csv: codes a store gave us directly (for example an exclusive code
from skinChemists, or codes from a store's affiliate newsletter). Columns: store,code,title,url,regions,end,terms,exclusive
(regions: space-separated, e.g. "UK IE"; empty = all; end: YYYY-MM-DD; exclusive: yes for a Butyfy-only code).
"""
import csv, json, os, sys, urllib.error, urllib.request
from datetime import date

sys.path.insert(0, os.path.dirname(__file__))
from awin_feeds import NOT_BEAUTY, store_name  # same store names as the price offers
import re

PUB = os.environ.get("AWIN_PUBLISHER_ID", "3178907")
TOKEN = os.environ.get("AWIN_API_TOKEN", "").strip()
OUT = "data/offers.json"
MANUAL = "data/coupons-manual.csv"
# Awin country code -> our region
RG = {"US": "US", "CA": "CA", "GB": "UK", "DE": "DE", "FR": "FR", "ES": "ES", "IT": "IT", "NL": "NL", "IE": "IE"}
EU = {"AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "GR", "HU", "LV", "LT", "LU", "MT", "PL", "PT", "RO", "SK", "SI", "SE", "NO", "CH"}
ALL = ["US", "CA", "UK", "DE", "FR", "ES", "IT", "NL", "IE", "EU"]


def regions(r):
    if not r or r.get("all"):
        return list(ALL)
    out = []
    for c in r.get("list") or []:
        cc = (c.get("countryCode") or "").upper()
        g = RG.get(cc) or ("EU" if cc in EU else None)
        if g and g not in out:
            out.append(g)
    return out


def fetch():
    url = f"https://api.awin.com/publisher/{PUB}/promotions"
    got, page = [], 1
    while True:
        body = json.dumps({"filters": {"membership": "joined", "type": "all", "status": "active"},
                           "pagination": {"page": page, "pageSize": 200}}).encode()
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": "butyfy-offers/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.load(r)
        rows = d.get("data") if isinstance(d, dict) else d
        rows = rows or []
        got += rows
        total = (d.get("pagination") or {}).get("total") if isinstance(d, dict) else None
        if len(rows) < 200 or (total and len(got) >= total) or page >= 20:
            return got
        page += 1


def clean(o):
    adv = o.get("advertiser") or {}
    if NOT_BEAUTY.search(adv.get("name") or ""):
        return None  # joined store that doesn't sell beauty (eSIM)
    v = o.get("voucher") or {}
    code = (v.get("code") or "").strip() or None
    if o.get("type") == "voucher" and not code:
        return None  # a code we are not allowed to see
    rg = regions(o.get("regions"))
    if not rg:
        return None  # only countries we cover
    return {"id": f"awin-{o.get('promotionId')}", "store": re.sub(r"\s+(GBP|USD|EUR|CAD)$", "", store_name(adv.get("name"))), "advertiser_id": adv.get("id"),
            "type": "code" if code else "offer", "code": code, "exclusive": bool(v.get("exclusive")),
            "title": (o.get("title") or "").strip(), "desc": (o.get("description") or "").strip(),
            "terms": (o.get("terms") or "").strip(), "start": (o.get("startDate") or "")[:10], "end": (o.get("endDate") or "")[:10],
            "url": o.get("urlTracking") or o.get("url"), "regions": rg, "source": "Awin"}


def manual():
    if not os.path.exists(MANUAL):
        return []
    out = []
    for i, r in enumerate(csv.DictReader(open(MANUAL, encoding="utf-8"))):
        if not (r.get("store") and (r.get("code") or r.get("title")) and r.get("url")):
            continue
        out.append({"id": f"manual-{i}", "store": r["store"].strip(), "type": "code" if r.get("code") else "offer",
                    "code": (r.get("code") or "").strip() or None, "exclusive": (r.get("exclusive") or "").strip().lower() in ("yes", "true", "1"), "title": (r.get("title") or "").strip(),
                    "desc": "", "terms": (r.get("terms") or "").strip(), "start": "", "end": (r.get("end") or "").strip(),
                    "url": r["url"].strip(), "regions": [x.strip() for x in (r.get("regions") or "").split()] or list(ALL),
                    "source": "store"})
    return out


def main():
    today = date.today().isoformat()
    offers = []
    if TOKEN:
        try:
            raw = fetch()
            offers = [c for c in map(clean, raw) if c]
            print(f"Awin offers: {len(raw)} from joined stores, {len(offers)} for our countries "
                  f"({sum(1 for o in offers if o['code'])} with a code)")
        except (urllib.error.URLError, ValueError, OSError) as ex:
            print(f"Awin offers: request failed ({ex}); keeping the last saved list")
            offers = [o for o in (json.load(open(OUT)) if os.path.exists(OUT) else []) if o.get("source") == "Awin"]
    else:
        print("Awin offers: AWIN_API_TOKEN not set (create it at ui.awin.com/awin-api); skipping")
        offers = [o for o in (json.load(open(OUT)) if os.path.exists(OUT) else []) if o.get("source") == "Awin"]
    offers += manual()
    offers = [o for o in offers if not o["end"] or o["end"] >= today]  # never show an expired code
    seen, uniq = set(), []
    for o in offers:
        k = (o["store"].lower(), o["code"] or o["title"].lower())
        if k not in seen:
            seen.add(k); uniq.append(o)
    json.dump(uniq, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Offers saved: {len(uniq)} ({len({o['store'] for o in uniq})} stores)")


if __name__ == "__main__":
    main()
