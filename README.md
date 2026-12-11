# Butyfy listing site

A free, static price-listing site for butyfy.com: beauty products with each store's price in Egypt (EGP) and Saudi Arabia (SAR), in Arabic and English. The data in `data/products.json` is SAMPLE data until real listings are added.

## Files

- `index.html`: the whole site (no build step)
- `data/products.json`: the products and prices the site shows
- `data/listings-template.csv`: the columns for the listings sheet (one row per product, country and store)
- `scripts/update_listings.py`: turns the sheet into `products.json`
- `.github/workflows/weekly-update.yml`: runs that script every Friday and publishes the new prices
- `CNAME`: tells GitHub Pages to serve the site on butyfy.com

## Going live for $0 (GitHub Pages + your GoDaddy domain)

1. Create a free GitHub account and a **public** repository (for example `butyfy-site`). Pages is free for public repos.
2. Upload these files to it.
3. In the repo: Settings > Pages > Source: "Deploy from a branch", branch `main`, folder `/`. Custom domain: `butyfy.com`, then tick "Enforce HTTPS" once it is offered.
4. In GoDaddy: My Products > butyfy.com > DNS. Replace the existing `@` A record(s) with these four, and point `www` at GitHub:

| Type | Name | Value |
| --- | --- | --- |
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| CNAME | www | YOUR-GITHUB-USERNAME.github.io |

DNS changes can take up to a few hours. Check GitHub's current values in its Pages docs before changing DNS.

## Weekly price updates

1. Make a Google Sheet with the columns in `data/listings-template.csv`.
2. File > Share > Publish to web > CSV, copy the link.
3. In the repo: Settings > Secrets and variables > Actions > New secret `SHEET_CSV_URL` with that link.
4. The workflow runs every Friday 08:00 Cairo time (or from the Actions tab with "Run workflow").

Prices in the sheet are entered by hand from each store's page, with affiliate links once the Amazon and Noon affiliate accounts are approved. Automatic Amazon prices come later, through Amazon's Creators API, once the Associates account has qualifying sales.

## Smart price features (added 2026-12-11)

- **Price per unit**: `scripts/smart_prices.py` reads each product's size from its name or from Open Beauty Facts and the site shows price per fl oz (US, Canada) or per 100 ml / 100 g. Home page sort: "Best value".
- **Price history and fake-sale check**: every scheduled build saves prices to `data/price-history.json`. After 30 days a store's price gets flags: lowest in 90 days, % below or above its usual price, or "Fake sale?" when the store's "was" price (Awin RRP, eBay original price) was never charged in 90 days.
- **At your door**: shipping rules per store in `data/stores.json` (free-shipping minimum, fee), plus sales tax (US, Canada) or VAT included.
- **Buy now or wait**: `data/sale-calendar.json` lists the big sales and when they usually start. Update the dates when stores announce them.
- **Dupe finder**: `scripts/dupes.py` (workflow "Find dupes", monthly) fetches ingredient lists from Open Beauty Facts and matches other brands with the same key ingredients into `data/dupes.json`.
- **Seller trust**: eBay seller rating, and a warning on marketplace prices far below every other store.
