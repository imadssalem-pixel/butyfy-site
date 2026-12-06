"""Approved visitor reviews from the Google Form responses sheet -> data/reviews.json.

The form ("Butyfy product review") writes to the 'Form Responses 1' tab of the weekly
prices spreadsheet. Only rows with 'yes' in the approved column are published.
Run: python scripts/reviews.py  (REVIEWS_CSV_URL overrides the default link)
"""
import csv, io, json, os, urllib.request

URL = os.environ.get("REVIEWS_CSV_URL") or (
    "https://docs.google.com/spreadsheets/d/e/2PACX-1vQLo9VtYK_3YP7c70bwqcWnwesg7Oqi5Ufd1eWvqpBN0wpYw9k28JqniNuYSRhfy_RZfMsKb7G_DFE7"
    "/pub?gid=489785544&single=true&output=csv")


def main():
    try:
        with urllib.request.urlopen(URL, timeout=60) as r:
            rows = list(csv.reader(io.StringIO(r.read().decode("utf-8-sig"))))
    except Exception as ex:
        print("reviews: could not read sheet, keeping old data:", ex)
        return
    out = {}
    for row in rows[1:]:
        row += [""] * (6 - len(row))
        ts, pid, rating, text, name, ok = (c.strip() for c in row[:6])
        if ok.lower() not in ("yes", "y", "1", "true") or not pid or not text:
            continue
        try:
            stars = max(1, min(5, int(float(rating))))
        except ValueError:
            continue
        out.setdefault(pid, []).append({"stars": stars, "text": text[:1500], "name": (name or "Shopper")[:40], "date": ts.split(" ")[0]})
    for v in out.values():
        v.sort(key=lambda r: (-r["stars"], -len(r["text"])))  # best reviews first
    json.dump(out, open("data/reviews.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"reviews: {sum(map(len, out.values()))} approved for {len(out)} products")


if __name__ == "__main__":
    main()
