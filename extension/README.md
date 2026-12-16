# Butyfy price checker (Chrome extension)

On a product page at Walmart, eBay, Sephora, Ulta, Target, Amazon, Boots, Lookfantastic or Cult Beauty,
shows a small "Cheaper at X for $Y" box when butyfy.com knows a lower price for the same product.

- `background.js`: downloads https://butyfy.com/ext/v1/prices.json (built daily by
  `scripts/build_extension_data.py` in the site workflow) at most every 20 hours and keeps it in
  `chrome.storage.local`. Matching runs here, on the device.
- `match.js`: same rules as `scripts/match.py` (most name words + same size; a barcode wins).
  If the page shows a size and our product has none, there is no match, so we never claim a
  price for a different size.
- `content.js`: reads name, brand, barcode and price from the page's schema.org JSON-LD
  (Amazon: `#productTitle`, `#bylineInfo`, `.a-offscreen`), shows the box in a closed shadow DOM.
  The box only appears when another store is cheaper than the page price (or when the page price
  can't be read). It links to the Butyfy product page, never straight to a store with an
  affiliate tag: Amazon Associates and other networks restrict affiliate links in browser
  extensions, and Chrome Web Store has strict affiliate rules.
- `popup.html/js`: on/off switch, price list date, the current tab's match.
- `store/`: Chrome Web Store listing text, screenshots, promo tile.

## Try it locally
chrome://extensions → Developer mode → Load unpacked → pick this `extension` folder.

## Make the upload zip
    cd extension && zip -r ../butyfy-extension-1.0.0.zip . -x 'store/*' 'README.md'

Raise `version` in manifest.json for every new upload.
