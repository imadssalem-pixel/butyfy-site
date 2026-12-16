# Chrome Web Store listing: Butyfy – Beauty Price Checker

Copy each field into the Chrome Web Store Developer Dashboard (chrome.google.com/webstore/devconsole).

## Store listing tab

**Name** (from manifest): Butyfy – Beauty Price Checker

**Summary** (from manifest, max 132 characters):
See when a beauty product is cheaper at another store while you shop at Sephora, Ulta, Walmart, eBay, Target, Amazon and more.

**Description:**

Paying too much for your moisturizer, mascara or shampoo? Butyfy checks for you.

Shop the way you always do. When you open a beauty product at Sephora, Ulta, Walmart, eBay, Target, Amazon, Boots, Lookfantastic or Cult Beauty, Butyfy looks up the same product in its price list. If another store sells it for less, a small box in the corner tells you where and how much you save: "Cheaper at Walmart for $12.97, save $4.03".

WHY BUTYFY
• Same product, same size. A travel size or value pack is never passed off as "cheaper".
• Private by design. The match happens on your own device. The pages you visit are never sent to Butyfy or anyone else.
• Fresh prices. The price list is updated every day from butyfy.com, the free beauty price comparison site.
• Quiet. The box only appears when there is a real saving, and you can close it or switch it off from the toolbar.
• Free, no account, no ads in the extension.

HOW IT WORKS
1. Install Butyfy and keep shopping as usual.
2. On a product page, Butyfy compares the price you see with the prices it knows from other stores.
3. Click "Compare all prices on Butyfy" to see every store's price for that product.

Butyfy covers skincare, haircare, makeup, fragrance and body care in the US, Canada, the UK and Europe, with more stores added over time.

Privacy policy: https://butyfy.com/extension-privacy.html

**Category:** Shopping
**Language:** English

**Graphic assets** (in this folder):
- Icon 128x128: ../icons/icon-128.png
- Screenshots 1280x800: screenshot-1-price-box.png, screenshot-2-popup.png
- Small promo tile 440x280: promo-tile-440x280.png

**Official URL:** https://butyfy.com (pick it once butyfy.com is verified in Search Console for the same Google account)
**Homepage URL:** https://butyfy.com
**Support URL:** https://butyfy.com/about.html

## Privacy practices tab

**Single purpose:**
Shows shoppers when the beauty product on the store page they are viewing is sold for less at another store, using Butyfy's public price list.

**Permission justification: storage**
Saves Butyfy's public price list (downloaded once a day) so it does not have to be downloaded for each page, the user's on/off setting, and the last match per tab for the toolbar popup.

**Host permission justification (content script on store sites)**
The content script runs only on the supported stores (Walmart, eBay, Sephora, Ulta, Target, Amazon, Boots, Lookfantastic, Cult Beauty). On a product page it reads the product name, brand, barcode and price to find the same product in the price list, and shows a small price box. It does not run on any other site and does not change the store page's content, links or cookies.

**Remote code:** No, I am not using remote code. (The price list is plain JSON data; no scripts are downloaded.)

**Data usage:** tick nothing. The extension does not collect or transmit user data: page details are read and matched only on the device, and the only network request is a download of the same public price file for every user.
Tick the three certifications (no selling data, no unrelated use, no creditworthiness use).

**Privacy policy URL:** https://butyfy.com/extension-privacy.html

## Distribution tab
- Visibility: Public
- Regions: All regions (or United States, Canada, United Kingdom and EU countries)
- Free
