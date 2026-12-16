// Butyfy price checker: runs on product pages of the supported stores.
// Reads only the product's name, brand, barcode and price from the page, asks the extension's
// own background worker (on this device) for a match, and shows a small box when Butyfy found
// the same product cheaper at another store.
(() => {
  if (window.top !== window || window.__butyfy) return;
  window.__butyfy = true;

  const STORES = [
    [/(^|\.)walmart\.(com|ca)$/, "Walmart"], [/(^|\.)ebay\./, "eBay"], [/(^|\.)amazon\./, "Amazon"],
    [/(^|\.)target\.com$/, "Target"], [/(^|\.)ulta\.com$/, "Ulta"], [/(^|\.)sephora\./, "Sephora"],
    [/(^|\.)boots\.com$/, "Boots"], [/(^|\.)lookfantastic\./, "Lookfantastic"], [/(^|\.)cultbeauty\./, "Cult Beauty"],
  ];
  function storeName(host) {
    for (const [re, n] of STORES) if (re.test(host)) return n;
    return host;
  }
  function region(host, path) {
    if (/\.co\.uk$|(^|\.)boots\.com$|(^|\.)lookfantastic\.com$/.test(host)) return "UK";
    if (/\.ca$/.test(host) || (/sephora\.com$/.test(host) && /^\/ca\//.test(path))) return "CA";
    if (/\.de$/.test(host)) return "DE";
    if (/\.fr$/.test(host)) return "FR";
    if (/\.es$/.test(host)) return "ES";
    if (/\.it$/.test(host)) return "IT";
    if (/\.nl$/.test(host)) return "NL";
    if (/\.ie$/.test(host)) return "IE";
    return "US";
  }

  const num = (v) => {
    if (v === undefined || v === null) return null;
    let s = String(v).replace(/[^\d.,]/g, "");
    if (/,\d{2}$/.test(s) && !/\.\d{2}$/.test(s)) s = s.replace(/\./g, "").replace(",", ".");
    else s = s.replace(/,/g, "");
    const n = parseFloat(s);
    return n > 0 ? n : null;
  };
  const txt = (sel) => { const el = document.querySelector(sel); return el ? el.textContent.trim().replace(/\s+/g, " ") : ""; };
  const meta = (sel) => { const el = document.querySelector(sel); return el ? el.getAttribute("content") || "" : ""; };

  // Product data from the page's own schema.org JSON-LD (Walmart, Sephora, Ulta, eBay, Target...).
  function fromJsonLd() {
    const found = [];
    const walk = (o) => {
      if (!o || typeof o !== "object") return;
      if (Array.isArray(o)) return o.forEach(walk);
      const t = [].concat(o["@type"] || []).join(" ");
      if (/\bProduct\b|ProductGroup/.test(t)) found.push(o);
      if (o["@graph"]) walk(o["@graph"]);
      if (o.hasVariant && !/\bProduct\b/.test(t)) walk(o.hasVariant);
    };
    for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
      try { walk(JSON.parse(s.textContent)); } catch (e) { /* not JSON */ }
    }
    const p = found.find((x) => x.name);
    if (!p) return null;
    let offer = [].concat(p.offers || [])[0] || {};
    if (!offer.price && !offer.lowPrice && p.hasVariant) offer = [].concat([].concat(p.hasVariant)[0].offers || [])[0] || {};
    const brand = typeof p.brand === "string" ? p.brand : (p.brand && (p.brand.name || [].concat(p.brand)[0]?.name)) || "";
    return {
      title: String(p.name), brand: String(brand || ""),
      gtin: p.gtin13 || p.gtin12 || p.gtin14 || p.gtin8 || p.gtin || p.upc || "",
      price: num(offer.price ?? offer.lowPrice ?? (offer.priceSpecification || {}).price),
      currency: offer.priceCurrency || (offer.priceSpecification || {}).priceCurrency || "",
    };
  }

  function fromAmazon() {
    const title = txt("#productTitle");
    if (!title) return null;
    const byline = txt("#bylineInfo").replace(/^(Visit the|Brand:|Marke:|Marque\s*:|Besuche den|Visiter la boutique)\s*/i, "").replace(/\s*(Store|Shop|-Store|Boutique)$/i, "");
    const priceText = txt("#corePrice_feature_div .a-offscreen") || txt("#corePriceDisplay_desktop_feature_div .a-offscreen") || txt(".a-price .a-offscreen");
    const cur = /£/.test(priceText) ? "GBP" : /€/.test(priceText) ? "EUR" : /C\$|CDN/.test(priceText) ? "CAD" : /\$/.test(priceText) ? (location.hostname.endsWith(".ca") ? "CAD" : "USD") : "";
    return { title, brand: byline, gtin: "", price: num(priceText), currency: cur };
  }

  function readPage() {
    const host = location.hostname.replace(/^www\./, "");
    const store = storeName(host);
    let p = store === "Amazon" ? fromAmazon() : fromJsonLd();
    if (!p) return null; // not a product page
    if (!p.price) p.price = num(meta('meta[property="product:price:amount"]') || meta('meta[itemprop="price"]'));
    if (!p.currency) p.currency = meta('meta[property="product:price:currency"]') || meta('meta[itemprop="priceCurrency"]');
    return { ...p, store, region: region(host, location.pathname) };
  }

  // ---------- the box ----------
  let host = null;
  const dismissed = new Set();
  function remove() { if (host) { host.remove(); host = null; } }
  function money(v, cur) {
    try { return new Intl.NumberFormat(navigator.language || "en-US", { style: "currency", currency: cur }).format(v); }
    catch (e) { return v.toFixed(2) + " " + cur; }
  }
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function show(res) {
    remove();
    if (!res || dismissed.has(res.id) || !res.offers.length) return;
    if (res.pagePrice && !res.cheaper) return; // this store already has the best price we know
    host = document.createElement("div");
    host.style.cssText = "all:initial;position:fixed;z-index:2147483646;right:16px;bottom:16px;";
    const root = host.attachShadow({ mode: "closed" });
    const c = res.currency;
    const head = res.cheaper
      ? `<div class="k">Cheaper at <b>${esc(res.cheaper.store)}</b></div>
         <div class="big"><span class="best">${money(res.cheaper.price, c)}</span>
         <span class="save">Save ${money(res.cheaper.save, c)} (${res.cheaper.pct}%)</span></div>`
      : `<div class="k">Butyfy price check</div>
         <div class="big"><span class="best">${money(res.offers[0].price, c)}</span>
         <span class="save">at ${esc(res.offers[0].store)}</span></div>`;
    const rest = res.offers.slice(1, 3)
      .map((o) => `<li><span>${esc(o.store)}</span><b>${money(o.price, c)}</b></li>`).join("");
    root.innerHTML = `<style>
      :host{all:initial}
      .box{box-sizing:border-box;width:300px;background:#fff;color:#17162B;border:1px solid #E3E4EE;border-radius:16px;
        box-shadow:0 10px 30px rgba(23,22,43,.18);font:14px/1.4 Inter,"Segoe UI",system-ui,-apple-system,sans-serif;padding:14px 14px 12px;
        animation:in .25s ease-out}
      @keyframes in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
      .top{display:flex;align-items:center;gap:8px;margin-bottom:8px}
      .logo{width:22px;height:22px;border-radius:6px;background:#C42563;color:#fff;font:800 13px/22px system-ui,sans-serif;text-align:center}
      .brand{font-weight:700;font-size:13px;letter-spacing:-.01em}
      .x{margin-left:auto;border:0;background:none;color:#5C5B73;font-size:20px;line-height:1;cursor:pointer;padding:2px 4px;border-radius:6px}
      .x:hover{background:#F4F5F9}
      .k{font-size:15px}
      .big{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin:2px 0 6px}
      .best{font-size:24px;font-weight:800;color:#13795B;letter-spacing:-.02em}
      .save{font-size:13px;color:#13795B;font-weight:600}
      ul{list-style:none;margin:0 0 8px;padding:0;border-top:1px solid #E3E4EE}
      li{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid #E3E4EE;font-size:13px;color:#5C5B73}
      li b{color:#17162B}
      .m{font-size:12px;color:#5C5B73;margin:0 0 10px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
      a.go{display:flex;align-items:center;justify-content:center;min-height:40px;border-radius:999px;background:#C42563;color:#fff;
        text-decoration:none;font-weight:600;font-size:14px}
      a.go:hover{background:#A81F5A}
      @media (prefers-color-scheme:dark){
        .box{background:#1C1B2E;color:#F1F0FA;border-color:#2E2D45}
        .x{color:#B3B2CA}.x:hover{background:#12111F}
        .best,.save{color:#5FD4A8} ul,li{border-color:#2E2D45} li,.m{color:#B3B2CA} li b{color:#F1F0FA}
        a.go{background:#FF6FA0;color:#12111F}
      }
    </style>
    <div class="box" role="dialog" aria-label="Butyfy price check">
      <div class="top"><div class="logo">B.</div><div class="brand">Butyfy</div>
        <button class="x" title="Close" aria-label="Close">×</button></div>
      ${head}
      ${rest ? `<ul>${rest}</ul>` : ""}
      <p class="m" title="${esc(res.brand + " " + res.name)}">${esc(res.brand)} ${esc(res.name)}</p>
      <a class="go" href="${esc(res.url)}" target="_blank" rel="noopener">Compare all prices on Butyfy</a>
    </div>`;
    root.querySelector(".x").addEventListener("click", () => { dismissed.add(res.id); remove(); });
    document.documentElement.appendChild(host);
  }

  // ---------- run, and run again when a store's single-page app changes product ----------
  let lastKey = "";
  function check(attempt) {
    const page = readPage();
    if (!page) {
      if (attempt < 4) setTimeout(() => check(attempt + 1), 1500); // JSON-LD can arrive late
      return;
    }
    const key = location.href + "|" + page.title;
    if (key === lastKey) return;
    lastKey = key;
    try {
      chrome.runtime.sendMessage({ type: "lookup", page }, (res) => {
        if (chrome.runtime.lastError) return;
        show(res);
      });
    } catch (e) { /* extension was reloaded */ }
  }
  let href = location.href;
  setInterval(() => {
    if (location.href !== href) { href = location.href; lastKey = ""; remove(); setTimeout(() => check(0), 1200); }
  }, 1000);
  check(0);
})();
