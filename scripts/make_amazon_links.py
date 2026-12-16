"""Turn the product list (data/top-us-products.csv) into listings rows with an Amazon US
search link carrying the Associates tag. No price is stored: Amazon's rules only allow prices
that come from its own API, so the site shows a "See price" button instead.

Usage: python scripts/make_amazon_links.py data/top-us-products.csv data/listings.csv
"""
import csv, json, os, sys, urllib.parse

TAG = os.environ.get("AMAZON_TAG", "butyfy-20")

STORES = [  # (source, search URL prefix). Plain store search links, no prices: the site shows "See price".
    ("Walmart", "https://www.walmart.com/search?q="),
    ("Target", "https://www.target.com/s?searchTerm="),
    ("Ulta", "https://www.ulta.com/search?search="),
]

# Extra stores, only for brands they actually sell (search links; Skimlinks turns them into affiliate links).
SEPHORA = """Sephora Collection|Béis|Foreo|NuFACE|Solawave|Dermaflash|Herbivore|Mount Lai|Sigma Beauty|Kevyn Aucoin|Shu Uemura|Lashify|ZitSticka|Slip|Kitsch|Lelet NY|Emi Jay|Olive & June|Rare Beauty|Fenty Beauty|Charlotte Tilbury|Too Faced|Benefit|Urban Decay|Huda Beauty|Tarte|Anastasia Beverly Hills|NARS|Laneige|Drunk Elephant|Tatcha|Glow Recipe|Supergoop!|Summer Fridays|Sol de Janeiro|Olaplex|K18|Moroccanoil|Briogeo|Living Proof|Ouai|Kérastase|Amika|Bumble and bumble|Gisou|Dyson|Dior|Chanel|Yves Saint Laurent|Lancôme|Giorgio Armani|Prada|Valentino|Gucci|Marc Jacobs|Tom Ford|Maison Margiela|Maison Francis Kurkdjian|Kayali|Phlur|Glossier|Kosas|Merit|Makeup by Mario|Hourglass|Kylie Cosmetics|Saie|Sunday Riley|Youth To The People|Fresh|Estée Lauder|SK-II|Dr. Jart+|Peter Thomas Roth|Farmacy|Biossance|Shiseido|Murad|First Aid Beauty|The Ordinary|Paula's Choice|Byredo|Burberry|Dolce&Gabbana|Viktor&Rolf|Jean Paul Gaultier|Carolina Herrera|Versace|Paco Rabanne|Mugler|Givenchy|Juliette Has a Gun|Kopari|Necessaire|Verb|Drybar|Color Wow|ghd|T3|Beautyblender|Clinique|Bio Ionic|Billie Eilish|Creed|Parfums de Marly|Make Up For Ever|IT Cosmetics|Kiehl's|Origins|Mario Badescu|Bubble|Naturium|Innisfree|Laura Mercier|Saie|Isle of Paradise|St. Tropez|Tan-Luxe|Fur|Megababe|Ariana Grande""".split("|")
DRUG = """OPI|Essie|Sally Hansen|Kiss|Tweezerman|Goody|Scünci|Ardell|EcoTools|Conair|Revlon|Invisibobble|Seche Vite|Mr. Pumice|CeraVe|La Roche-Posay|Neutrogena|Cetaphil|Olay|Aveeno|Garnier|L'Oréal Paris|Maybelline|e.l.f.|NYX|essence|Milani|Wet n Wild|Covergirl|Revlon|Physicians Formula|Bioré|Differin|PanOxyl|Mighty Patch|Hero Cosmetics|Vaseline|Aquaphor|Eucerin|Nivea|Dove|Jergens|Gold Bond|AmLactin|Palmer's|Bio-Oil|Native|Secret|Degree|Old Spice|Burt's Bees|Carmex|ChapStick|Banana Boat|Coppertone|Sun Bum|Pantene|Head & Shoulders|TRESemmé|Herbal Essences|OGX|Garnier Fructis|Garnier Whole Blends|Aussie|Suave|John Frieda|Batiste|Not Your Mother's|SheaMoisture|Mielle|Cantu|Crest|Colgate|Oral-B|Listerine|Gillette|Schick|Veet|Nair|Vanicream|Simple|Pond's|St. Ives|Thayers|Nizoral|Rogaine|Got2b|Hello|Bondi Sands|Philips Sonicare|Waterpik|Eva NYC|Kristin Ess|Tree Hut|Dr. Bronner's|Method|Carol's Daughter|As I Am|Nexxus|Wet Brush|Conair|Real Techniques|EltaMD|Bioderma|Avène|Kopari|Nutrafol|Billie|Flamingo|Hempz|Soap & Glory|Lume|O'Keeffe's""".split("|")
IHERB = """COSRX|Beauty of Joseon|Anua|Round Lab|Skin1004|Torriden|Innisfree|Some By Mi|Medicube|Mielle|The Ordinary|Paula's Choice|Thayers|Dr. Bronner's|Sun Bum|Burt's Bees|Byoma|Naturium|Bubble|Laneige|Mario Badescu|SheaMoisture|Cantu|Hello|Bio-Oil|Palmer's|Vanicream|Aquaphor|CeraVe""".split("|")
EXTRA = [  # (store, search URL prefix, rule)
    ("Sephora", "https://www.sephora.com/search?keyword=", lambda r: r["brand"] in SEPHORA),
    ("CVS", "https://www.cvs.com/search?searchTerm=", lambda r: r["brand"] in DRUG),
    ("Walgreens", "https://www.walgreens.com/search/results.jsp?Ntt=", lambda r: r["brand"] in DRUG),
    ("Nordstrom", "https://www.nordstrom.com/sr?keyword=", lambda r: r["cat"] == "frag" or r["brand"] in ("Dyson", "ghd", "T3", "Charlotte Tilbury", "Tom Ford", "Dior", "Chanel")),
    ("iHerb", "https://www.iherb.com/search?kw=", lambda r: r["brand"] in IHERB),
]

# UK stores (search links). They join Awin, so once Awin approves Butyfy these become affiliate links and feeds.
US_ONLY = set("""Covergirl|Wet n Wild|Physicians Formula|Gold Bond|AmLactin|Jergens|Secret|Degree|Old Spice|ChapStick|Banana Boat|Coppertone|Suave|Not Your Mother's|Crest|Schick|Nair|Vanicream|Thayers|Rogaine|Waterpik|Kristin Ess|Eva NYC|Flamingo|Billie|Lume|O'Keeffe's|Mighty Patch|Hero Cosmetics|Differin|PanOxyl|Mr. Pumice""".split("|"))
PRESTIGE = set(SEPHORA)
UK = [  # (store, search URL prefix, rule)
    ("Boots", "https://www.boots.com/sitesearch?searchTerm=", lambda r: r["brand"] not in US_ONLY and (r["brand"] in DRUG or r["brand"] in IHERB or r["cat"] in ("frag", "acc") or r["brand"] in ("Clinique", "Estée Lauder", "Benefit", "Lancôme", "No7", "Olaplex", "Dyson", "ghd"))),
    ("Superdrug", "https://www.superdrug.com/search?text=", lambda r: r["brand"] not in US_ONLY and (r["brand"] in DRUG or r["brand"] in IHERB or r["cat"] == "acc")),
    ("Lookfantastic", "https://www.lookfantastic.com/search?q=", lambda r: r["brand"] not in US_ONLY and (r["brand"] in PRESTIGE or r["brand"] in IHERB or r["cat"] in ("skin", "hair", "frag"))),
    ("Cult Beauty", "https://www.cultbeauty.co.uk/search?q=", lambda r: r["brand"] in PRESTIGE),
]

# Europe (EUR) and Canada (CAD) stores, plain search links. Lookfantastic, Notino and Douglas run programmes on
# Awin/other networks; Amazon.ca and Walmart.ca are covered by Sovrn/Skimlinks once approved.
EU = [
    ("Notino", "https://www.notino.de/search.asp?exps=", lambda r: r["brand"] not in US_ONLY),
    ("Douglas", "https://www.douglas.de/de/search?q=", lambda r: r["brand"] not in US_ONLY and r["cat"] != "acc"),
    ("Lookfantastic", "https://www.lookfantastic.com/search?q=", lambda r: r["brand"] not in US_ONLY and (r["brand"] in PRESTIGE or r["brand"] in IHERB or r["cat"] in ("skin", "hair", "frag"))),
]
# Europe country by country (Emad 2026-12-10). "EU" stays as "Other Europe" with the links above.
# Lookfantastic, Notino, Douglas and Flaconi each run a separate shop per country.
NOT_US = lambda r: r["brand"] not in US_ONLY
LF = lambda r: r["brand"] not in US_ONLY and (r["brand"] in PRESTIGE or r["brand"] in IHERB or r["cat"] in ("skin", "hair", "frag"))
EU_COUNTRIES = {
    "DE": [("Notino", "https://www.notino.de/search.asp?exps=", NOT_US),
           ("Douglas", "https://www.douglas.de/de/search?q=", lambda r: NOT_US(r) and r["cat"] != "acc"),
           ("Flaconi", "https://www.flaconi.de/search/?q=", lambda r: NOT_US(r) and r["cat"] in ("frag", "skin", "makeup", "hair")),
           ("Lookfantastic", "https://www.lookfantastic.de/search?q=", LF)],
    "FR": [("Notino", "https://www.notino.fr/search.asp?exps=", NOT_US),
           ("Lookfantastic", "https://www.lookfantastic.fr/search?q=", LF)],
    "ES": [("Notino", "https://www.notino.es/search.asp?exps=", NOT_US),
           ("Douglas", "https://www.douglas.es/es/search?q=", lambda r: NOT_US(r) and r["cat"] != "acc"),
           ("Lookfantastic", "https://www.lookfantastic.es/search?q=", LF)],
    "IT": [("Notino", "https://www.notino.it/search.asp?exps=", NOT_US),
           ("Douglas", "https://www.douglas.it/it/search?q=", lambda r: NOT_US(r) and r["cat"] != "acc"),
           ("Lookfantastic", "https://www.lookfantastic.it/search?q=", LF)],
    "NL": [("Notino", "https://www.notino.nl/search.asp?exps=", NOT_US),
           ("Douglas", "https://www.douglas.nl/nl/search?q=", lambda r: NOT_US(r) and r["cat"] != "acc"),
           ("bol", "https://www.bol.com/nl/nl/s/?searchtext=", NOT_US),
           ("Lookfantastic", "https://www.lookfantastic.nl/search?q=", LF)],
    "IE": [("Boots", "https://www.boots.ie/sitesearch?searchTerm=", lambda r: NOT_US(r) and (r["brand"] in DRUG or r["brand"] in IHERB or r["cat"] in ("frag", "acc"))),
           ("Lookfantastic", "https://www.lookfantastic.ie/search?q=", LF)],
}
# Middle East: Amazon's local stores (own Associates programmes, sign-up needed per country), noon, Jumia (Egypt),
# Miswag (Iraq) and iHerb, which ships to all four. Plain search links until each programme approves Butyfy.
ME = {
    "EG": [("Amazon.eg", "https://www.amazon.eg/s?k=", lambda r: True),
           ("noon", "https://www.noon.com/egypt-en/search/?q=", lambda r: r["brand"] not in US_ONLY),
           ("Jumia", "https://www.jumia.com.eg/catalog/?q=", lambda r: r["brand"] not in US_ONLY)],
    "SA": [("Amazon.sa", "https://www.amazon.sa/s?k=", lambda r: True),
           ("noon", "https://www.noon.com/saudi-en/search/?q=", lambda r: r["brand"] not in US_ONLY),
           ("iHerb", "https://sa.iherb.com/search?kw=", lambda r: r["brand"] in IHERB)],
    "AE": [("Amazon.ae", "https://www.amazon.ae/s?k=", lambda r: True),
           ("noon", "https://www.noon.com/uae-en/search/?q=", lambda r: r["brand"] not in US_ONLY),
           ("iHerb", "https://ae.iherb.com/search?kw=", lambda r: r["brand"] in IHERB)],
    "IQ": [("Miswag", "https://miswag.com/search?q=", lambda r: r["brand"] not in US_ONLY),
           ("iHerb", "https://www.iherb.com/search?kw=", lambda r: r["brand"] in IHERB)],
}
CA = [
    ("Walmart.ca", "https://www.walmart.ca/search?q=", lambda r: True),
    ("Sephora", "https://www.sephora.com/ca/en/search?keyword=", lambda r: r["brand"] in SEPHORA),
]

# Direct product links Emad pasted from Amazon's SiteStripe bar (scripts/amazon_asins.py reads the sheet).
# "NO" = Amazon doesn't sell it: no Amazon button. Without an ASIN the button stays an Amazon search.
ASINS_FILE = "data/amazon-asins.json"

def load_asins():
    try:
        return json.load(open(ASINS_FILE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def main(src, out):
    rows = list(csv.DictReader(open(src, encoding="utf-8-sig")))
    asins = load_asins()
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "cat", "brand", "name", "country", "source", "price", "url", "image", "rank"])
        w.writeheader()
        n = 0
        for r in rows:
            q = urllib.parse.quote_plus(f'{r["brand"]} {r["name"]}')
            asin = asins.get(r["id"]) or ""
            # amazon.com for every region: the US tag earns in the UK, Canada and EU through Global Earning.
            amz_url = None if asin == "NO" else (f"https://www.amazon.com/dp/{asin}/?tag={TAG}" if asin else f"https://www.amazon.com/s?k={q}&tag={TAG}")
            if amz_url:
                w.writerow({"id": r["id"], "cat": r["cat"], "brand": r["brand"], "name": r["name"], "country": "US",
                            "source": "Amazon", "price": "", "url": amz_url, "image": "", "rank": r.get("rank", "")})
            for source, prefix in STORES:
                w.writerow({"id": r["id"], "cat": r["cat"], "brand": r["brand"], "name": r["name"], "country": "US",
                            "source": source, "price": "", "url": prefix + q, "image": "", "rank": r.get("rank", "")})
                n += 1
            for source, prefix, ok in EXTRA:
                if ok(r):
                    w.writerow({"id": r["id"], "cat": r["cat"], "brand": r["brand"], "name": r["name"], "country": "US",
                                "source": source, "price": "", "url": prefix + q, "image": "", "rank": r.get("rank", "")})
                    n += 1
            for source, prefix, ok in UK:
                if ok(r):
                    w.writerow({"id": r["id"], "cat": r["cat"], "brand": r["brand"], "name": r["name"], "country": "UK",
                                "source": source, "price": "", "url": prefix + q, "image": "", "rank": r.get("rank", "")})
                    n += 1
            # Amazon "Global Earning": the US tag (butyfy-20) also pays when shoppers in the UK, Canada and EU
            # countries click an amazon.com link; Amazon sends them to their local store.
            for country in ("UK", "EU", "CA") + tuple(EU_COUNTRIES) if amz_url else ():
                w.writerow({"id": r["id"], "cat": r["cat"], "brand": r["brand"], "name": r["name"], "country": country,
                            "source": "Amazon", "price": "", "url": amz_url, "image": "", "rank": r.get("rank", "")})
            for country, stores in (("EU", EU), ("CA", CA)) + tuple(EU_COUNTRIES.items()) + tuple(ME.items()):
                for source, prefix, ok in stores:
                    if ok(r):
                        w.writerow({"id": r["id"], "cat": r["cat"], "brand": r["brand"], "name": r["name"], "country": country,
                                    "source": source, "price": "", "url": prefix + q, "image": "", "rank": r.get("rank", "")})
                        n += 1
    print(f"Wrote {n + len(rows)} rows to {out}")

if __name__ == "__main__":
    main(*sys.argv[1:3])
