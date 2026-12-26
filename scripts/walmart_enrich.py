"""Add real Walmart prices and photos to data/products.json using the Walmart Affiliate API (walmart.io).

Needs (GitHub secrets):
  WALMART_CONSUMER_ID   Consumer ID from walmart.io (default set in the workflow)
  WALMART_PRIVATE_KEY   the matching RSA private key (PEM text, the whole file)
  WALMART_KEY_VERSION   key version shown next to the key on walmart.io (default 1)
Optional:
  WALMART_PUBLISHER_ID  Impact publisher ID. Without it the links still work but earn nothing;
                        add it once Walmart's affiliate program (via Impact) approves Butyfy.

For each product: search Walmart for brand + name, keep in-stock items whose brand matches, take
the cheapest, and replace the plain Walmart search link with a priced "Walmart" offer. Walmart's
clean catalog photo replaces any other photo (except Celixi's own photos).

New products: each run also searches Walmart by brand (best sellers first, beauty and personal
care only). Items we don't list yet become new products with their Walmart price and photo,
kept in data/walmart-new.json so push builds re-add them without spending calls. Quota: 5,000 calls a day, so a live run
does at most WALMART_MAX_CALLS (default 4,500) searches; results are saved in data/walmart.json.
"""
import base64, json, os, re, subprocess, tempfile, time, urllib.error, urllib.parse, urllib.request

API = "https://developer.api.walmart.com/api-proxy/service/affil/product/v2/search"
NEW = "data/walmart-new.json"  # product id -> full product record found by brand search
BRANDS = "data/walmart-brands.json"  # brand -> date last searched
CACHE = "data/walmart.json"  # product id -> {"price", "url", "image", "image_large", "was"}; saved by live runs


def signer(consumer_id, key_pem, key_version):
    """Walmart IO signs each request: RSA-SHA256 over 'consumerId\\ntimestamp\\nkeyVersion\\n'."""
    kf = tempfile.NamedTemporaryFile("w", delete=False, suffix=".pem")
    pem = key_pem.strip().replace("\\n", "\n")
    if "BEGIN" not in pem:  # bare base64 pasted without the header lines
        pem = "-----BEGIN PRIVATE KEY-----\n" + pem + "\n-----END PRIVATE KEY-----"
    kf.write(pem + "\n"); kf.close()

    def headers():
        ts = str(int(time.time() * 1000))
        msg = f"{consumer_id}\n{ts}\n{key_version}\n".encode()
        sig = subprocess.run(["openssl", "dgst", "-sha256", "-sign", kf.name], input=msg,
                             capture_output=True, check=True).stdout
        return {"WM_CONSUMER.ID": consumer_id, "WM_CONSUMER.INTIMESTAMP": ts,
                "WM_SEC.KEY_VERSION": key_version,
                "WM_SEC.AUTH_SIGNATURE": base64.b64encode(sig).decode(),
                "Accept": "application/json"}
    return headers


def search(headers, q, publisher, sort=None):
    params = {"query": q, "numItems": "25"}
    if sort:
        params["sort"] = sort
    if publisher:
        params["publisherId"] = publisher
    url = f"{API}?{urllib.parse.urlencode(params)}"
    for wait in (20, 60, 120, None):  # Walmart answers 429 when calls come too fast: slow down, retry
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers()), timeout=30) as r:
                return json.load(r).get("items", [])
        except urllib.error.HTTPError as ex:
            if ex.code != 429 or wait is None:
                raise
            time.sleep(wait)


def link(item, publisher):
    """Tracking link (earns) once there is an Impact publisher ID, else the plain walmart.com page."""
    t = item.get("productTrackingUrl") or ""
    if publisher and t:
        return t.replace("|PUBID|", publisher)
    u = urllib.parse.parse_qs(urllib.parse.urlparse(t).query).get("u", [""])[0]
    return u or item.get("productUrl") or f"https://www.walmart.com/ip/{item.get('itemId')}"


def norm(s):
    return (s or "").lower().replace("'", "").replace("’", "").replace("&", "and").strip()


def record(item, publisher):
    c = {"price": round(float(item["salePrice"]), 2), "url": link(item, publisher)}
    if item.get("upc"):
        c["upc"] = str(item["upc"])
    if item.get("msrp") and float(item["msrp"]) > c["price"]:
        c["was"] = round(float(item["msrp"]), 2)
    # Walmart's own deal flags (Rollback, Clearance, Special Buy), shown on the Coupons & Deals page.
    # They come with the search answer we already get, so they cost no extra calls.
    tags = [t for k, t in (("rollBack", "Rollback"), ("rollback", "Rollback"), ("clearance", "Clearance"), ("specialBuy", "Special Buy"))
            if item.get(k) is True or str(item.get(k)).lower() == "true"]
    if tags:
        c["tag"] = sorted(set(tags))[0] if len(set(tags)) == 1 else " · ".join(sorted(set(tags)))
    img = item.get("largeImage") or item.get("mediumImage")
    if img:
        c["image"] = re.sub(r"odnHeight=\d+&odnWidth=\d+", "odnHeight=450&odnWidth=450", img)  # card size
        c["image_large"] = re.sub(r"odnHeight=\d+&odnWidth=\d+", "odnHeight=1000&odnWidth=1000", img)
    return c


BEAUTY_PATH = re.compile(r"/(beauty|personal care)/", re.I)
SKIP = re.compile(r"supplement|vitamin|protein|gift card|cbd|condom|lubric|medicine|pain relief|diaper|baby formula|toy", re.I)


def norm_key(s):
    return " ".join(re.findall(r"[a-z0-9]+", (s or "").lower()))


def discover(headers, data, publisher, budget, today):
    """Search Walmart by brand; return {id: product} for beauty items we don't list yet."""
    from awin_feeds import cat_of
    found = json.load(open(NEW, encoding="utf-8")) if os.path.exists(NEW) else {}
    seen = json.load(open(BRANDS, encoding="utf-8")) if os.path.exists(BRANDS) else {}
    keys = {norm_key(p["brand"]) + "|" + norm_key(p["name"]) for p in data["products"]}
    keys |= {norm_key(p["brand"]) + "|" + norm_key(p["name"]) for p in found.values()}
    ids = {p["id"] for p in data["products"]} | set(found)
    count = {}
    for p in data["products"]:
        count[p["brand"]] = count.get(p["brand"], 0) + 1
    # Brands never searched first (biggest brands first), then the longest-ago searched.
    # A brand is searched again after 14 days, so most of the quota goes to prices.
    cutoff = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 14 * 86400))
    brands = sorted((b for b in count if seen.get(b, "") <= cutoff), key=lambda b: (seen.get(b, ""), -count[b]))
    calls = added = 0
    stop_brands = time.time() + 60 * 15  # brand search gets at most 15 minutes
    for b in brands:
        if calls >= budget or time.time() > stop_brands:
            break
        calls += 1
        try:
            items = search(headers, b, publisher, sort="bestseller")
        except Exception as ex:
            print("brand search failed:", b, ex)
            if "429" in str(ex):
                break
            continue
        seen[b] = today
        nb = norm(b)
        for i in items:
            if not (i.get("salePrice") and i.get("stock", "Available") == "Available" and norm(i.get("brandName")) == nb):
                continue
            path, name = i.get("categoryPath") or "", (i.get("name") or "").strip()
            if not BEAUTY_PATH.search("/" + path + "/") or SKIP.search(name + " " + path):
                continue
            c = cat_of(path, name)
            if not c or not (i.get("largeImage") or i.get("mediumImage")):
                continue
            nm = re.sub(r"^" + re.escape(b) + r"\s*[-:,]?\s*", "", name, flags=re.I) or name
            k = norm_key(b) + "|" + norm_key(nm)
            if k in keys:
                continue
            pid = re.sub(r"[^a-z0-9]+", "-", f"{b} {nm}".lower()).strip("-")[:90]
            if pid in ids:
                pid = f"{pid[:80]}-wm{i.get('itemId')}"
            r = record(i, publisher)
            found[pid] = {"id": pid, "cat": c, "brand": b, "name": nm, "image": r.get("image"), "upc": r.get("upc"),
                          "image_large": r.get("image_large"), "rank": 9999, "added": today,
                          "offers": {"US": [{"source": "Walmart", **{x: r[x] for x in ("price", "url", "was") if x in r}}]}}
            keys.add(k); ids.add(pid); added += 1
        time.sleep(0.6)
    json.dump(found, open(NEW, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(seen, open(BRANDS, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"Walmart brand search: {calls} brands searched, {added} new products ({len(found)} in total)")
    return calls


def add_new(data):
    """Add the products found by brand search that the site doesn't list yet."""
    if not os.path.exists(NEW):
        return 0
    found = json.load(open(NEW, encoding="utf-8"))
    ids = {p["id"] for p in data["products"]}
    keys = {norm_key(p["brand"]) + "|" + norm_key(p["name"]) for p in data["products"]}
    new = [p for pid, p in found.items() if pid not in ids and norm_key(p["brand"]) + "|" + norm_key(p["name"]) not in keys]
    # Emad 2026-12-15: Walmart products higher in the categories. Each one ranks right behind its
    # brand's best-selling product, in Walmart's best-seller order (found is saved in that order),
    # so they mix in with the brand's other products instead of all coming last.
    best = {}
    for p in data["products"]:
        try: r = int(p.get("rank") or 9999)
        except (TypeError, ValueError): r = 9999
        b = p["brand"].lower(); best[b] = min(best.get(b, 9999), r)
    pos = {}
    for p in new:
        b = p["brand"].lower(); pos[b] = pos.get(b, 0) + 1
        p["rank"] = min(best.get(b, 9999), 9000) + pos[b]
    for p in new:  # card-size photo (the API's largeImage is 2000px)
        if p.get("image"):
            p["image"] = re.sub(r"odnHeight=\d+&odnWidth=\d+", "odnHeight=450&odnWidth=450", p["image"])
    data["products"].extend(new)
    return len(new)


def apply(data, cache):
    added = photos = 0
    for p in data["products"]:
        c = cache.get(p["id"])
        if not c or "price" not in c or c.get("v") != 2:
            continue  # keep the plain Walmart search link (v1 = cheapest-by-brand, not trusted)
        from match import wrong_match, wrong_version
        if wrong_match(p["name"], c.get("title")):
            # travel size, 2-pack, set, other version...: not the same product (Emad 2026-12-22).
            # Same product in another size: no price, but its photo stays until the right size is found.
            if not wrong_version(p["name"], c.get("title")) and c.get("image") and not p.get("image"):
                p["image"] = c["image"]
            continue
        us = [o for o in p["offers"].setdefault("US", []) if o.get("source") != "Walmart"]
        o = {"source": "Walmart", "price": c["price"], "url": c["url"]}
        if c.get("was"):
            o["was"] = c["was"]  # Walmart's list price, checked by the fake-discount detector
        if c.get("tag"):
            o["tag"] = c["tag"]  # Rollback / Clearance / Special Buy
        us.append(o)
        p["offers"]["US"] = us; added += 1
        if c.get("upc") and not p.get("upc"):
            p["upc"] = c["upc"]  # lets the eBay step find the exact same product
        # Emad 2026-12-15: Walmart's photo replaces every other photo (eBay, store feeds), except
        # Celixi's own photos.
        if c.get("image") and p.get("brand", "").lower() != "celixi":
            p["image"] = c["image"]; photos += 1
            if c.get("image_large"):
                p["image_large"] = c["image_large"]
    return added, photos


def main():
    load = lambda: json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    data = json.load(open("data/products.json", encoding="utf-8"))
    save = lambda: json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # Push builds reuse the last live run's results, so the daily quota is only spent by the
    # scheduled (every 2 days) and manual runs.
    if os.environ.get("WALMART_MODE") == "cache":
        a, ph = apply(data, load()); n = add_new(data); save()
        print(f"Walmart (cached): {a} offers, {ph} photos, {n} new products"); return
    cid = os.environ.get("WALMART_CONSUMER_ID", "").strip()
    key = os.environ.get("WALMART_PRIVATE_KEY", "")
    if not (cid and key.strip()):
        a, ph = apply(data, load()); n = add_new(data); save()
        print(f"No Walmart keys set, skipping live search (cached: {a} offers, {n} new products)"); return
    headers = signer(cid, key, os.environ.get("WALMART_KEY_VERSION", "").strip() or "1")
    publisher = os.environ.get("WALMART_PUBLISHER_ID", "").strip()
    cache = load()
    try:
        search(headers, "CeraVe Moisturizing Cream", publisher)
    except Exception as ex:  # wrong keys or no API access yet must not stop the site build
        body = ex.read().decode(errors="replace")[:300] if hasattr(ex, "read") else ""
        print("Walmart test search failed (keys wrong, or the app has no Affiliate API access yet):", ex, body)
        a, ph = apply(data, cache); add_new(data); save(); return
    limit = int(os.environ.get("WALMART_MAX_CALLS", "4500"))
    today = time.strftime("%Y-%m-%d")
    # Part of the daily quota finds new products by brand; the rest prices products we list.
    limit -= discover(headers, data, publisher, int(os.environ.get("WALMART_BRAND_CALLS", "1500")), today)

    def rank(p):
        try: return int(p.get("rank") or 99999)
        except (TypeError, ValueError): return 99999
    # Never-checked products first (those without a photo first, then most popular), then refresh the rest.
    # Emad 2026-12-15: build real comparisons first: products that already have an eBay price go first.
    has_eb = lambda p: any(o.get("source") == "eBay" and o.get("price") is not None for o in p["offers"].get("US", []))
    ebay = json.load(open("data/ebay.json", encoding="utf-8")) if os.path.exists("data/ebay.json") else {}
    from match import wrong_match
    for p in data["products"]:  # travel sizes / multi-packs matched before 2026-12-22: search them again first
        c = cache.get(p["id"]) or {}
        if "price" in c and c.get("v") == 2 and wrong_match(p["name"], c.get("title")):
            c["v"] = 1
    todo = sorted(data["products"], key=lambda p: (cache.get(p["id"], {}).get("v") == 2, not (has_eb(p) or "price" in ebay.get(p["id"], {})), rank(p)))
    calls = fails = 0
    # Time limit: a long run holds up every other site update (they queue behind it), and saving
    # progress now and then means a cancelled run keeps what it found.
    stop_at = time.time() + 60 * float(os.environ.get("WALMART_MAX_MINUTES", "45"))
    for p in todo:
        if calls >= limit:
            print(f"Stopped at {limit} searches (daily quota)"); break
        if time.time() > stop_at:
            print(f"Stopped after {os.environ.get('WALMART_MAX_MINUTES', '45')} minutes ({calls} searches); the next run continues"); break
        if calls and calls % 300 == 0:
            json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        calls += 1
        try:
            items = search(headers, f'{p["brand"]} {p["name"]}', publisher)
        except Exception as ex:
            print("search failed:", p["id"], ex); fails += 1
            if "429" in str(ex) or fails >= 50:
                print("Too many failures, stopping Walmart step"); break
            continue
        brand = norm(p["brand"])
        good = [i for i in items if i.get("salePrice") and i.get("stock", "Available") == "Available"
                and (norm(i.get("brandName")) == brand or norm(i.get("name")).startswith(brand))]
        if not good:
            cache[p["id"]] = {"none": today, "v": 2}  # no match: don't search it again before the others
            continue
        from match import best as best_match, wrong_match
        good = [i for i in good if not wrong_match(p["name"], i.get("name"))]
        best = best_match(p["brand"], p["name"], good, lambda i: i.get("name"), lambda i: float(i["salePrice"]))
        if best is None:
            cache[p["id"]] = {"none": today, "v": 2}
            continue
        cache[p["id"]] = {**record(best, publisher), "v": 2, "title": (best.get("name") or "")[:120]}
        time.sleep(0.6)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    a, ph = apply(data, cache); n = add_new(data); save()
    print(f"Walmart: {a} offers, {ph} photos ({calls} price searches), {n} new products added")


if __name__ == "__main__":
    main()
