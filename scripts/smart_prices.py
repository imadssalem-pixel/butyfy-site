"""Smart price signals for every product. Runs in the build after the store prices are in
data/products.json (sheet, eBay, Awin) and before build_site.py.

Adds to data/products.json (the build copy; only the price history is committed):
  * p["size"]       {"v": 473, "u": "ml"|"g"} from the name ("16 oz", "2 x 50ml") or Open Beauty
                    Facts' quantity (data/obf-details.json). The site shows price per oz / per 100 ml.
  * offer["deal"]   from data/price-history.json, once an offer has 30+ days of history:
                    low90 (lowest price in 90 days), drop (% under its usual price),
                    high (% over its usual price), fake (the store's "was" price that it never
                    actually charged in 90 days).
  * offer["trust"]  seller signals: store type, eBay seller rating, price far below other stores.
  * offer["ship"]   shipping rule for the 'At your door' total (data/stores.json).
  * p["wait"]       per region: buy now, or wait N days for a big sale (data/sale-calendar.json),
                    with last year's drop for this product when the history has it.
And appends today's prices to data/price-history.json.
"""
import json, os, re
from datetime import date, timedelta

TODAY = date.fromisoformat(os.environ.get("TODAY") or date.today().isoformat())
HIST = "data/price-history.json"
MIN_DAYS = 30   # days of history before deal flags show
KEEP_DAYS = 400 # a year+ so last year's sale can be compared

def one_store_name(hist):
    """"UK|iHerb GBP" became "UK|iHerb" (2026-12-26): keep that history under the new name."""
    for stores in hist.values():
        for k in [k for k in stores if re.search(r" (GBP|USD|EUR)$", k)]:
            old = stores.pop(k)
            stores.setdefault(re.sub(r" (GBP|USD|EUR)$", "", k), old)
    return hist

def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default

# ---------- size ----------
GIFT_RE = re.compile(r"\b(set|kit|trio|duo|advent|collection|discovery|coffret|bundle|sampler|minis)\b", re.I)
SIZE_RE = re.compile(r"(?:(\d+)\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s*(fl\.?\s*oz|oz|ml|millilit(?:er|re)s?|l|litre|liter|g|gr|grams?|kg)\b", re.I)
PACK_RE = re.compile(r"\b(?:pack of|set of)\s*(\d+)|\b(\d+)[- ]?(?:pack|pk|count|ct)\b", re.I)
SOLID = {"makeup", "acc"}

def parse_size(text, cat=""):
    """'16 oz' -> (473.2, 'ml'); '2 x 50ml' -> (100, 'ml'); '1.7 oz' fragrance -> ml. None if unclear."""
    if not text or GIFT_RE.search(text):
        return None
    ms = list(SIZE_RE.finditer(text))
    if not ms:
        return None
    m = next((x for x in ms if x.group(3).lower() in ("ml", "g")), ms[0])  # "16 oz (473 ml)": use the metric one
    mult = int(m.group(1) or 1)
    v = float(m.group(2).replace(",", "."))
    u = re.sub(r"[.\s]", "", m.group(3).lower())
    if not m.group(1):
        pk = PACK_RE.search(text)
        if pk:
            mult = int(pk.group(1) or pk.group(2))
    if u in ("floz",):
        v, u = v * 29.5735, "ml"
    elif u == "oz":  # plain oz: liquids are fluid ounces, solids (powders, sticks) weight ounces
        v, u = (v * 28.3495, "g") if cat in SOLID else (v * 29.5735, "ml")
    elif u.startswith("millilit") or u == "ml":
        u = "ml"
    elif u in ("l", "litre", "liter"):
        v, u = v * 1000, "ml"
    elif u in ("g", "gr", "gram", "grams"):
        u = "g"
    elif u == "kg":
        v, u = v * 1000, "g"
    v *= mult
    if not (1 <= v <= 5000) or mult > 24:
        return None
    return {"v": round(v, 1), "u": u}

# ---------- price history ----------
LISTING = re.compile(r"(?:walmart|ebay)\.[a-z.]+/(?:ip|itm)/(?:[^/?#]*/)?(\d+)")

def other_listing(e, src, item, price):
    """True when Walmart or eBay now gives us another listing than the one in this history, so the old prices
    may belong to another size or product ($3.97 for the CeraVe travel tube on the 16 oz page, 2026-12-15).
    eBay sellers change all the time, so there a new listing only counts when the price jumps too."""
    if not (item and e.get("i") and e["i"] != item and e["h"]):
        return False
    return src != "eBay" or not 0.7 <= price / e["h"][-1][1] <= 1 / 0.7

def record(hist, p):
    """hist[pid][key] = {"h": [[date, price], ...] change points, "s": last seen date, "i": Walmart/eBay listing id}."""
    ds = TODAY.isoformat()
    for rg, offers in (p.get("offers") or {}).items():
        for o in offers:
            if o.get("price") is None:
                continue
            k = f'{rg}|{o["source"]}'
            e = hist.setdefault(p["id"], {}).setdefault(k, {"h": [], "s": ds})
            m = LISTING.search(o.get("url") or "")
            if m:
                if other_listing(e, o["source"], m.group(1), o["price"]):
                    e["h"] = []  # start again: the old prices are not this listing's
                e["i"] = m.group(1)
            h = e["h"]
            if h and h[-1][0] == ds:
                h[-1][1] = o["price"]
                if len(h) > 1 and h[-2][1] == o["price"]:
                    h.pop()
            elif not h or h[-1][1] != o["price"]:
                h.append([ds, o["price"]])
            e["s"] = ds

def daily(e, start, end):
    """Price for each day from start to end (inclusive) the offer was seen; gaps longer than 10 days are skipped."""
    h = e["h"]
    if not h:
        return []
    out, i = [], 0
    last_seen = date.fromisoformat(e["s"])
    d = max(start, date.fromisoformat(h[0][0]))
    while d <= min(end, last_seen):
        while i + 1 < len(h) and date.fromisoformat(h[i + 1][0]) <= d:
            i += 1
        out.append(h[i][1])
        d += timedelta(days=1)
    return out

def usual(prices):
    """The price charged on the most days (ties: the higher one, so a short sale never becomes 'usual')."""
    c = {}
    for x in prices:
        c[x] = c.get(x, 0) + 1
    return max(c, key=lambda x: (c[x], x))

def deal(e, price, was):
    first = date.fromisoformat(e["h"][0][0]) if e.get("h") else TODAY
    if (TODAY - first).days < MIN_DAYS:
        return None
    past = daily(e, TODAY - timedelta(days=90), TODAY - timedelta(days=1))
    if len(past) < MIN_DAYS - 5:
        return None
    u, lo, hi = usual(past), min(past), max(past)
    d = {"usual": u}
    if price <= lo and price < u * 0.97:
        d["low90"] = True
    if price <= u * 0.9:
        d["drop"] = round((1 - price / u) * 100)
    elif price >= u * 1.1:
        d["high"] = round((price / u - 1) * 100)
    if was and was > price * 1.1 and hi < was * 0.95:
        d["fake"] = {"was": was, "max90": hi}
    return d

# ---------- buy now or wait ----------
def bf(year):
    nov1 = date(year, 11, 1)
    thu = nov1 + timedelta(days=(3 - nov1.weekday()) % 7 + 21)
    return thu + timedelta(days=1)

def event_dates(ev, year):
    if ev.get("exact"):
        s = date.fromisoformat(ev["exact"])
        return s, s + timedelta(days=ev.get("days", 1) - 1)
    s = bf(year) if ev.get("rule") == "black-friday" else date(year, *map(int, ev["start"].split("-")))
    return s, s + timedelta(days=ev.get("days", 1) - 1)

def next_events(cal, rg, stores):
    out = []
    for ev in cal.get("events", []):
        if rg not in ev.get("regions", []):
            continue
        if ev.get("stores") and not set(ev["stores"]) & stores:
            continue
        for y in (TODAY.year - 1, TODAY.year, TODAY.year + 1):
            if ev.get("exact") and y != int(ev["exact"][:4]):
                continue
            s, en = event_dates(ev, y)
            if en >= TODAY:
                out.append((s, en, ev, y))
                break
    return sorted(out, key=lambda x: x[0])

def last_year_drop(entries, ev, y):
    """How much lower this product's lowest price was during the same sale last year, vs. the month before."""
    s, en = event_dates(ev, y - 1)
    best = None
    for e in entries:
        during = daily(e, s, en)
        before = daily(e, s - timedelta(days=30), s - timedelta(days=1))
        if len(during) >= 1 and len(before) >= 14:
            pct = round((1 - min(during) / usual(before)) * 100)
            best = pct if best is None else max(best, pct)
    return best if best and best >= 5 else None

def wait_advice(p, hist, cal):
    out = {}
    for rg, offers in (p.get("offers") or {}).items():
        priced = [o for o in offers if o.get("price") is not None]
        if not priced:
            continue
        best = min(priced, key=lambda o: o["price"])
        if (best.get("deal") or {}).get("low90") or (best.get("deal") or {}).get("drop"):
            out[rg] = {"now": True, "why": "low"}
            continue
        stores = {o["source"] for o in priced}
        for s, en, ev, y in next_events(cal, rg, stores):
            days = (s - TODAY).days
            if days > 45:
                break
            entries = [hist.get(p["id"], {}).get(f'{rg}|{st}') for st in (ev.get("stores") or stores)]
            ly = last_year_drop([x for x in entries if x], ev, y)
            out[rg] = {"now": days <= 0, "event": ev["name"], "days": max(days, 0), "ends": (en - TODAY).days, **({"ly": ly} if ly else {})}
            break
        else:
            if (best.get("deal") or {}).get("high"):
                out[rg] = {"now": False, "why": "high", "pct": best["deal"]["high"]}
    return out

# ---------- seller trust ----------
def trust(o, rg, stores, med):
    st = stores.get(f'{rg}|{o["source"]}') or {}
    t = {"type": st.get("type") or "retailer"}
    s = o.get("seller")
    if s:
        pct, n = s.get("p"), s.get("n") or 0
        t["seller"] = s
        if pct is not None and (pct < 97 or n < 50):
            t["check"] = "low-rating" if pct is not None and pct < 97 else "new-seller"
    if med and o["price"] < med * 0.6 and t["type"] == "marketplace":
        t["check"] = t.get("check") or "too-cheap"
    return t

def prune_ebay(hist, ratio=0.7):
    """Emad 2026-12-22: an eBay price more than 30% below Walmart (then Amazon, else the cheapest other store)
    is hidden on the site, so it must not count in history either (lowest-since line, price drops, charts).
    Removes such eBay points from every product's history; returns how many products changed."""
    changed = 0
    for pid, series in hist.items():
        hit = False
        for k in [k for k in series if k.endswith("|eBay")]:
            rg = k.split("|")[0]
            last = lambda src: (series.get(f"{rg}|{src}") or {}).get("h", [[None, None]])[-1][1]
            ref = last("Walmart") or last("Amazon")
            if not ref:
                others = [e["h"][-1][1] for kk, e in series.items() if kk.startswith(rg + "|") and kk != k and e.get("h")]
                ref = min(others) if others else None
            if not ref:
                continue
            h = series[k]["h"]
            keep = [pt for pt in h if pt[1] >= ratio * ref]
            if len(keep) != len(h):
                hit = True
                series[k]["h"] = keep
        for k in [k for k in series if not series[k].get("h")]:
            del series[k]
        changed += hit
    return changed


def main():
    data = load("data/products.json", {"products": []})
    hist = one_store_name(load(HIST, {}))
    stores = load("data/stores.json", {})
    cal = load("data/sale-calendar.json", {})
    details = load("data/obf-details.json", {})
    sized = flagged = 0
    for p in data["products"]:
        sz = parse_size(p["name"], p.get("cat"))
        if not sz and details.get(p["id"], {}).get("q"):
            sz = parse_size(details[p["id"]]["q"], p.get("cat"))
        if sz:
            p["size"] = sz; sized += 1
        record(hist, p)
        for rg, offers in (p.get("offers") or {}).items():
            prices = sorted(o["price"] for o in offers if o.get("price") is not None)
            for o in offers:
                if o.get("price") is None:
                    continue
                others = [x for x in prices if x != o["price"]] if len(prices) >= 3 else []
                med = others[len(others) // 2] if others else None
                o["trust"] = trust(o, rg, stores, med)
                rule = stores.get(f'{rg}|{o["source"]}')
                if rule and any(rule.get(k) is not None for k in ("free_from", "note", "days", "returns")):
                    # days = usual delivery time ("2-5"), returns = days of free returns: only for stores with a checked policy
                    o["ship"] = {k: rule[k] for k in ("free_from", "fee", "note", "days", "returns") if rule.get(k) is not None}
                e = hist.get(p["id"], {}).get(f'{rg}|{o["source"]}')
                dl = deal(e, o["price"], o.get("was")) if e else None
                if dl and len(dl) > 1:
                    o["deal"] = dl; flagged += 1
        w = wait_advice(p, hist, cal)
        if w:
            p["wait"] = w
    print(f"Price history: removed too-cheap eBay prices from {prune_ebay(hist)} products")
    for pid in [k for k, v in hist.items() if not v]:
        del hist[pid]
    # forget offers not seen for KEEP_DAYS
    cut = (TODAY - timedelta(days=KEEP_DAYS)).isoformat()
    for pid in list(hist):
        for k in list(hist[pid]):
            e = hist[pid][k]
            if e["s"] < cut:
                del hist[pid][k]; continue
            while len(e["h"]) > 1 and e["h"][1][0] <= cut:
                e["h"].pop(0)
        if not hist[pid]:
            del hist[pid]
    json.dump(hist, open(HIST, "w", encoding="utf-8"), separators=(",", ":"))
    json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Smart prices: {sized} sizes, {flagged} deal flags, history for {len(hist)} products")

if __name__ == "__main__":
    main()
