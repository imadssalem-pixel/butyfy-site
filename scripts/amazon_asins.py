"""Read the "Amazon direct links" Google Sheet and save data/amazon-asins.json.

Emad fills the sheet by hand: he opens each product on amazon.com and pastes the link from
Amazon's SiteStripe bar (Associates tag butyfy-20). We never search or copy from amazon.com:
Amazon's Associates rules forbid automated access. This script only reads the pasted links.

Sheet layout: a few how-to lines at the top, then a header row that starts with "id", then one
row per product. Column "Amazon link (SiteStripe)" holds the pasted link, NO when Amazon doesn't
sell the product, or nothing yet.

Output: {"<product id>": "<ASIN>" | "NO" | ""}. Every product in the sheet is listed, filled or
not: build_site.py marks them all as top picks so they lead their category on the first page.
If the sheet can't be read, the saved file is kept as it is.

Usage: python scripts/amazon_asins.py [CSV URL or path]   (default: $AMAZON_SHEET_CSV_URL)
"""
import csv, io, json, os, re, sys, urllib.request

OUT = "data/amazon-asins.json"
ASIN_RE = re.compile(r"(?:/dp/|/gp/product/|/gp/aw/d/|/exec/obidos/asin/|/o/ASIN/)([A-Z0-9]{10})(?:[/?&#]|$)", re.I)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def short_target(url):
    """amzn.to short link (SiteStripe's default): read where it points, without opening Amazon."""
    try:
        opener = urllib.request.build_opener(NoRedirect)
        opener.open(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "butyfy-build"}), timeout=20)
    except urllib.error.HTTPError as e:
        return e.headers.get("Location") or ""
    except Exception:
        return ""
    return ""


def asin_of(link):
    link = (link or "").strip()
    if not link:
        return ""
    if link.upper() in ("NO", "N/A", "NA", "NONE", "-"):
        return "NO"
    if re.fullmatch(r"[A-Z0-9]{10}", link, re.I) and not link.isdigit():
        return link.upper()  # a bare ASIN typed in
    if re.match(r"https?://(www\.)?amzn\.(to|com)/", link):
        link = short_target(link) or link
    m = ASIN_RE.search(link)
    return m.group(1).upper() if m else ""


def parse(text):
    rows = list(csv.reader(io.StringIO(text)))
    start = next((i for i, r in enumerate(rows) if r and r[0].strip().lower() == "id"), None)
    if start is None:
        raise ValueError("no header row starting with 'id'")
    head = [h.strip().lower() for h in rows[start]]
    col = next(i for i, h in enumerate(head) if h.startswith("amazon link"))
    out, bad = {}, []
    for r in rows[start + 1:]:
        pid = (r[0] if r else "").strip()
        if not pid:
            continue
        link = r[col] if len(r) > col else ""
        a = asin_of(link)
        if link.strip() and not a:
            bad.append(pid)
        out[pid] = a
    return out, bad


def main():
    src = (sys.argv[1:] or [os.environ.get("AMAZON_SHEET_CSV_URL", "")])[0]
    if not src:
        print("No AMAZON_SHEET_CSV_URL: keeping", OUT)
        return
    try:
        if src.startswith("http"):
            with urllib.request.urlopen(src, timeout=60) as r:
                text = r.read().decode("utf-8-sig")
        else:
            text = open(src, encoding="utf-8-sig").read()
        asins, bad = parse(text)
    except Exception as e:
        print(f"Could not read the Amazon sheet ({e}): keeping {OUT}")
        return
    if not asins:
        print(f"Amazon sheet has no product rows: keeping {OUT}")
        return
    json.dump(asins, open(OUT, "w", encoding="utf-8"), indent=1, sort_keys=True)
    n = sum(1 for v in asins.values() if v and v != "NO")
    print(f"Amazon sheet: {len(asins)} products, {n} with a direct link, "
          f"{sum(1 for v in asins.values() if v == 'NO')} not on Amazon")
    if bad:
        print("Links without a product code (check them in the sheet):", ", ".join(bad))


if __name__ == "__main__":
    main()
