"""Post 2 real-price posts a day to Bluesky (free, open API; Emad 2026-12-21 traffic ideas).

Reads dist/growth/posts.json (made by scripts/growth_pages.py from today's build, real prices only) and posts:
  1. one "same product, different price" post
  2. one viral-product or Beauty Price Index post
Each post has a link card to the product page (with the product photo when there is one) and clickable hashtags.
Picks rotate by date, so no state file is needed.

Needs repo secrets BLUESKY_HANDLE (e.g. butyfy.bsky.social) and BLUESKY_APP_PASSWORD
(Bluesky > Settings > Privacy and security > App passwords). Without them it does nothing.
"""
import json, os, re, sys, urllib.request
from datetime import date, datetime, timezone

API = "https://bsky.social/xrpc/"
HANDLE = os.environ.get("BLUESKY_HANDLE", "").strip().lstrip("@")
PASSWORD = os.environ.get("BLUESKY_APP_PASSWORD", "").strip()

def call(method, body=None, token=None, raw=None, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(API + method, data=data, method="POST" if data is not None else "GET")
    req.add_header("Content-Type", ctype)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())

def tag_facets(text):
    facets = []
    for m in re.finditer(r"(?<!\w)#([A-Za-z][A-Za-z0-9_]*)", text):
        start = len(text[:m.start()].encode())
        facets.append({"index": {"byteStart": start, "byteEnd": start + len(m.group(0).encode())},
                       "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": m.group(1)}]})
    return facets

def thumb(url, token):
    if not url.startswith("http"):
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ButyfyBot/1.0)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            ctype = r.headers.get_content_type()
            img = r.read(1_000_001)
        if len(img) > 1_000_000 or not ctype.startswith("image/"):
            return None
        return call("com.atproto.repo.uploadBlob", raw=img, token=token, ctype=ctype)["blob"]
    except Exception as ex:
        print(f"  no photo for card ({ex})")
        return None

def post(item, did, token):
    text = item["text"]
    if len(text) > 300:
        text = text[:299].rsplit("\n", 1)[0]
    ext = {"uri": item["url"], "title": item["title"][:300], "description": item["desc"][:300]}
    if (b := thumb(item.get("image", ""), token)):
        ext["thumb"] = b
    rec = {"$type": "app.bsky.feed.post", "text": text, "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
           "langs": ["en"], "facets": tag_facets(text), "embed": {"$type": "app.bsky.embed.external", "external": ext}}
    res = call("com.atproto.repo.createRecord", {"repo": did, "collection": "app.bsky.feed.post", "record": rec}, token=token)
    print(f"  posted: {res.get('uri')}")

def main():
    if not (HANDLE and PASSWORD):
        print("No BLUESKY_HANDLE / BLUESKY_APP_PASSWORD: skipping Bluesky posts")
        return
    fn = sys.argv[1] if len(sys.argv) > 1 else "dist/growth/posts.json"
    items = [i for i in json.load(open(fn, encoding="utf-8")) if i.get("region", "US") == "US"]
    gaps = [i for i in items if i["kind"] == "gap"]
    other = [i for i in items if i["kind"] != "gap"]
    day = date.today().toordinal()
    picks = ([gaps[day % len(gaps)]] if gaps else []) + ([other[day % len(other)]] if other else [])
    s = call("com.atproto.server.createSession", {"identifier": HANDLE, "password": PASSWORD})
    for it in picks:
        try:
            post(it, s["did"], s["accessJwt"])
        except Exception as ex:
            print(f"  Bluesky post failed: {ex}")
    print(f"Bluesky: {len(picks)} posts tried as @{HANDLE}")

if __name__ == "__main__":
    main()
