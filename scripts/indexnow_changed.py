"""List only the URLs that are new or changed since the live site, for IndexNow (Bing, Yandex...).

Bing powers ChatGPT search, our best source of real US visitors. IndexNow asks sites to submit
only new or updated URLs; sending all ~54,000 every day looks like spam and wastes crawl budget.
Compares the freshly built dist/sitemap-*.xml with the sitemaps live on butyfy.com (before
deploy): a URL is sent if it is new, or if its <lastmod> (date of a real price change) moved.
Writes indexnow-urls.txt (outside dist/, so it is not published).
"""
import glob
import os
import re
import urllib.request

SITE = "https://butyfy.com"
MAX = 10000  # IndexNow limit per request; keep one request a day


def rows(xml):
    out = {}
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>([^<]+)</loc>", block)
        if loc:
            lm = re.search(r"<lastmod>([^<]+)</lastmod>", block)
            out[loc.group(1)] = lm.group(1) if lm else None
    return out


def live():
    try:
        idx = urllib.request.urlopen(SITE + "/sitemap.xml", timeout=60).read().decode()
    except Exception as e:
        print("IndexNow list: live sitemap unreadable:", e)
        return None
    children = re.findall(r"<loc>([^<]+)</loc>", idx) if "<sitemapindex" in idx else []
    old = {} if children else rows(idx)
    for c in children:
        try:
            old.update(rows(urllib.request.urlopen(c, timeout=60).read().decode()))
        except Exception as e:
            print("IndexNow list: skipped", c, e)
    return old


def main():
    new = {}
    for fn in sorted(glob.glob("dist/sitemap-*.xml")):
        new.update(rows(open(fn, encoding="utf-8").read()))
    old = live()
    if old is None:  # can't compare: send only pages whose price changed in the last day or two
        dates = sorted({d for d in new.values() if d})[-2:]
        changed = [u for u, d in new.items() if d in dates]
    else:
        changed = [u for u, d in new.items() if u not in old or (d and old.get(u) != d)]
    # newest price changes first if over the limit
    changed.sort(key=lambda u: new[u] or "", reverse=True)
    changed = changed[:MAX]
    with open("indexnow-urls.txt", "w") as f:
        f.write("\n".join(changed) + ("\n" if changed else ""))
    print(f"IndexNow list: {len(changed)} new or changed URLs of {len(new)} in the sitemap")


if __name__ == "__main__":
    os.makedirs("dist", exist_ok=True)
    main()
