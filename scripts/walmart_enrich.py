"""Add real Walmart prices and photos to data/products.json using the Walmart Affiliate API (walmart.io).

Needs (GitHub secrets):
  WALMART_CONSUMER_ID   the Consumer ID walmart.io shows after the public key is uploaded
  WALMART_PRIVATE_KEY   the matching RSA private key (PEM text, the whole file)
  WALMART_KEY_VERSION   key version shown next to the key on walmart.io (default 1)
Optional:
  WALMART_PUBLISHER_ID  Impact publisher ID. Without it the links still work but earn nothing;
                        add it once Walmart's affiliate program (via Impact) approves Butyfy.

For each product: search Walmart for brand + name, keep in-stock items whose brand matches, take
the cheapest, and replace the plain Walmart search link with a priced "Walmart" offer. If the
product has no photo yet, use Walmart's product photo. Quota: 5,000 calls a day, so a live run
does at most WALMART_MAX_CALLS (default 4,500) searches; results are saved in data/walmart.json.
"""
import base64, json, os, re, subprocess, tempfile, time, urllib.parse, urllib.request

API = "https://developer.api.walmart.com/api-proxy/service/affil/product/v2/search"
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


def search(headers, q, publisher):
    params = {"query": q, "numItems": "25"}
    if publisher:
        params["publisherId"] = publisher
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers=headers())
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("items", [])


def link(item, publisher):
    """Tracking link (earns) once there is an Impact publisher ID, else the plain walmart.com page."""
    t = item.get("productTrackingUrl") or ""
    if publisher and t:
        return t.replace("|PUBID|", publisher)
    u = urllib.parse.parse_qs(urllib.parse.urlparse(t).query).get("u", [""])[0]
    return u or item.get("productUrl") or f"https://www.walmart.com/ip/{item.get('itemId')}"


def norm(s):
    return (s or "").lower().replace("'", "").replace("’", "").replace("&", "and").strip()


def apply(data, cache):
    added = photos = 0
    for p in data["products"]:
        c = cache.get(p["id"])
        if not c or "price" not in c:
            continue  # keep the plain Walmart search link
        us = [o for o in p["offers"].setdefault("US", []) if o.get("source") != "Walmart"]
        o = {"source": "Walmart", "price": c["price"], "url": c["url"]}
        if c.get("was"):
            o["was"] = c["was"]  # Walmart's list price, checked by the fake-discount detector
        us.append(o)
        p["offers"]["US"] = us; added += 1
        if c.get("image_large") and not p.get("image_large"):
            p["image_large"] = c["image_large"]
        if c.get("image") and not p.get("image"):
            p["image"] = c["image"]; photos += 1
    return added, photos


def main():
    load = lambda: json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    data = json.load(open("data/products.json", encoding="utf-8"))
    save = lambda: json.dump(data, open("data/products.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # Push builds reuse the last live run's results, so the daily quota is only spent by the
    # scheduled (every 2 days) and manual runs.
    if os.environ.get("WALMART_MODE") == "cache":
        a, ph = apply(data, load()); save()
        print(f"Walmart (cached): {a} offers, {ph} photos"); return
    cid = os.environ.get("WALMART_CONSUMER_ID", "").strip()
    key = os.environ.get("WALMART_PRIVATE_KEY", "")
    if not (cid and key.strip()):
        a, ph = apply(data, load()); save()
        print(f"No Walmart keys set, skipping live search (cached: {a} offers)"); return
    headers = signer(cid, key, os.environ.get("WALMART_KEY_VERSION", "").strip() or "1")
    publisher = os.environ.get("WALMART_PUBLISHER_ID", "").strip()
    cache = load()
    try:
        search(headers, "CeraVe Moisturizing Cream", publisher)
    except Exception as ex:  # wrong keys or no API access yet must not stop the site build
        body = ex.read().decode(errors="replace")[:300] if hasattr(ex, "read") else ""
        print("Walmart test search failed (keys wrong, or the app has no Affiliate API access yet):", ex, body)
        a, ph = apply(data, cache); save(); return
    limit = int(os.environ.get("WALMART_MAX_CALLS", "4500"))

    def rank(p):
        try: return int(p.get("rank") or 99999)
        except (TypeError, ValueError): return 99999
    # Never-checked products first (those without a photo first, then most popular), then refresh the rest.
    todo = sorted(data["products"], key=lambda p: (p["id"] in cache, bool(p.get("image")), rank(p)))
    today = time.strftime("%Y-%m-%d")
    calls = fails = 0
    for p in todo:
        if calls >= limit:
            print(f"Stopped at {limit} searches (daily quota)"); break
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
            cache[p["id"]] = {"none": today}  # no match: don't search it again before the others
            continue
        best = min(good, key=lambda i: float(i["salePrice"]))
        c = {"price": round(float(best["salePrice"]), 2), "url": link(best, publisher)}
        if best.get("msrp") and float(best["msrp"]) > c["price"]:
            c["was"] = round(float(best["msrp"]), 2)
        img = best.get("largeImage") or best.get("mediumImage")
        if img:
            c["image"] = img  # 450px
            c["image_large"] = re.sub(r"odnHeight=\d+&odnWidth=\d+", "odnHeight=1000&odnWidth=1000", img)
        cache[p["id"]] = c
        time.sleep(0.2)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    a, ph = apply(data, cache); save()
    print(f"Walmart: {a} offers, {ph} photos ({calls} searches)")


if __name__ == "__main__":
    main()
