/* Butyfy partner banners: official affiliate creatives (Awin) plus eBay Partner Network and Amazon
   links, shown until AdSense units are set in data/ads.json. Each spot <div class="pb" data-slot="wide|box|tall">
   gets a banner for the shopper's country, rotating every 12 seconds. Always labelled "Ad".
   Weights follow earnings per click / conversion rate from Awin (higher weight = shown more often).
   To add a new Awin store: copy its banner IDs from Awin > Toolbox > My Creative (s = creative ID,
   v = advertiser ID, q = the q number in the copied code). */
(function () {
  var AFF = 3178907, EPN = '5339273047', AMZ = 'butyfy-20';
  // Awin creatives: [creativeId, advertiserId, q, width, height]
  var AW = {
    surebeauty: { name: 'Surebeauty', w: 4, regions: ['US'],
      wide: [[4501523, 95819, 563079, 728, 90], [4315967, 95819, 563071, 728, 90], [4492891, 95819, 577925, 728, 90]],
      mob: [[4485412, 95819, 563072, 320, 100], [4316104, 95819, 563071, 320, 100], [4315955, 95819, 563076, 320, 100]],
      box: [[4531543, 95819, 563071, 300, 250], [4315986, 95819, 563079, 300, 250], [4480903, 95819, 563071, 300, 250], [4545585, 95819, 563079, 300, 250]],
      tall: [[4545587, 95819, 563079, 300, 600], [4771141, 95819, 563077, 300, 600], [4839533, 95819, 577925, 300, 600], [4501537, 95819, 563079, 300, 600]] },
    simbye: { name: 'Simbye', w: 3, regions: ['US', 'CA', 'UK', 'DE', 'FR', 'ES', 'IT', 'NL', 'IE', 'EU'],
      wide: [[5004443, 107814, 505212, 728, 90], [5004441, 107814, 505212, 728, 90], [5004420, 107814, 505212, 728, 90]],
      mob: [[5004426, 107814, 505212, 320, 100], [5004425, 107814, 505212, 320, 100], [5004398, 107814, 505212, 320, 100]],
      box: [[5004434, 107814, 505212, 300, 250], [5004433, 107814, 505212, 300, 250]],
      tall: [[5004438, 107814, 505212, 300, 600], [5004436, 107814, 505212, 300, 600]] },
    sbs: { name: 'Skin Beauty Solutions', w: 2, regions: ['US'],
      wide: [[4482750, 70070, 578609, 728, 90], [4482742, 70070, 578614, 728, 90], [4482740, 70070, 578609, 728, 90]],
      box: [[4696652, 70070, 597752, 300, 250], [4482752, 70070, 578609, 300, 250], [4482760, 70070, 578609, 300, 250]],
      tall: [[5003814, 70070, 624179, 240, 400], [4482759, 70070, 578609, 240, 400]] },
    mented: { name: 'Mented Cosmetics', w: 1, regions: ['US'],
      box: [[3937330, 96111, 519860, 640, 640], [3937329, 96111, 519860, 640, 640], [3937328, 96111, 519860, 640, 640]],
      tall: [[3937271, 96111, 519860, 495, 640], [3937269, 96111, 519860, 495, 640], [3937263, 96111, 519861, 495, 640]] }
  };
  // eBay Partner Network: country site, rotation id, site id
  var EB = { US: ['ebay.com', '711-53200-19255-0', 0], CA: ['ebay.ca', '706-53473-19255-0', 2], UK: ['ebay.co.uk', '710-53481-19255-0', 3],
    DE: ['ebay.de', '707-53477-19255-0', 77], FR: ['ebay.fr', '709-53476-19255-0', 71], ES: ['ebay.es', '1185-53479-19255-0', 186],
    IT: ['ebay.it', '724-53478-19255-0', 101], NL: ['ebay.nl', '1346-53482-19255-0', 146], IE: ['ebay.ie', '5282-53468-19255-0', 205], EU: ['ebay.de', '707-53477-19255-0', 77] };
  var TXT = {
    en: { ad: 'Ad', ebay: 'Beauty deals on eBay', ebayS: 'Skincare, makeup and fragrance, new and sealed, from top-rated sellers.', amz: 'Best-selling beauty on Amazon', amzS: 'See today’s top 100 in skincare, hair, makeup and fragrance.', shop: 'Shop now' },
    fr: { ad: 'Pub', ebay: 'Bons plans beauté sur eBay', ebayS: 'Soins, maquillage et parfums neufs, vendeurs les mieux notés.', amz: 'Meilleures ventes beauté sur Amazon', amzS: 'Le top 100 du jour en soins, cheveux, maquillage et parfum.', shop: 'Voir' },
    es: { ad: 'Anuncio', ebay: 'Ofertas de belleza en eBay', ebayS: 'Cuidado facial, maquillaje y perfumes nuevos, de vendedores top.', amz: 'Lo más vendido en belleza en Amazon', amzS: 'El top 100 de hoy en cuidado, cabello, maquillaje y perfume.', shop: 'Ver ofertas' },
    de: { ad: 'Anzeige', ebay: 'Beauty-Angebote bei eBay', ebayS: 'Pflege, Make-up und Düfte, neu und versiegelt, von Top-Verkäufern.', amz: 'Beauty-Bestseller bei Amazon', amzS: 'Die Top 100 von heute: Pflege, Haare, Make-up und Duft.', shop: 'Jetzt ansehen' }
  };
  var lang = (document.documentElement.lang || 'en').slice(0, 2), L = TXT[lang] || TXT.en;
  function region() {
    try { var s = localStorage.getItem('butyfy-region'); if (s) return s; } catch (e) {}
    var tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
    var EUC = { 'Europe/Berlin': 'DE', 'Europe/Busingen': 'DE', 'Europe/Paris': 'FR', 'Europe/Madrid': 'ES', 'Atlantic/Canary': 'ES', 'Africa/Ceuta': 'ES', 'Europe/Rome': 'IT', 'Europe/Amsterdam': 'NL', 'Europe/Dublin': 'IE' };
    if (EUC[tz]) return EUC[tz]; if (tz === 'Europe/London') return 'UK'; if (tz.indexOf('Europe/') === 0) return 'EU';
    if (/^America\/(Toronto|Vancouver|Edmonton|Winnipeg|Halifax|St_Johns|Regina|Montreal|Moncton|Whitehorse|Yellowknife|Iqaluit)$/.test(tz)) return 'CA';
    return 'US';
  }
  function mobile() { return window.matchMedia && window.matchMedia('(max-width: 760px)').matches; }
  function pool(slot, r) {
    var out = [], want = slot === 'wide' && mobile() ? 'mob' : slot;
    // Awin serves its own banner images (and may set cookies), so in Europe they wait for consent.
    var awinOk = !window.butyfyConsent || butyfyConsent.ok('ads');
    if (awinOk) Object.keys(AW).forEach(function (k) {
      var a = AW[k]; if (a.regions.indexOf(r) < 0) return;
      var list = a[want] || (want === 'mob' ? a.box : null) || (slot === 'tall' ? a.box : null); if (!list) return;
      for (var i = 0; i < a.w; i++) out.push({ aw: a, list: list });
    });
    if (EB[r]) { out.push({ ebay: EB[r] }); out.push({ ebay: EB[r] }); }
    out.push({ amz: 1 }); if (r === 'US' || r === 'CA') out.push({ amz: 1 });
    return out;
  }
  function el(t, c, x) { var n = document.createElement(t); if (c) n.className = c; if (x) n.textContent = x; return n; }
  function render(box, it, slot) {
    box.innerHTML = '';
    var a = el('a', 'pb-a'); a.target = '_blank'; a.rel = 'sponsored noopener';
    var tag = el('small', 'pb-tag');
    if (it.aw) {
      var c = it.list[Math.floor(Math.random() * it.list.length)], p = '?s=' + c[0] + '&v=' + c[1] + '&q=' + c[2] + '&r=' + AFF;
      a.href = 'https://www.awin1.com/cread.php' + p;
      var img = el('img'); img.src = 'https://www.awin1.com/cshow.php' + p; img.alt = it.aw.name; img.width = c[3]; img.height = c[4]; img.loading = 'lazy';
      img.style.aspectRatio = c[3] + ' / ' + c[4]; img.style.maxWidth = Math.min(c[3], 728) + 'px';
      a.appendChild(img); tag.textContent = L.ad + ' · ' + it.aw.name;
    } else {
      var house = el('span', 'pb-house pb-' + slot + (it.ebay ? ' pb-ebay' : ' pb-amz'));
      if (it.ebay) {
        a.href = 'https://www.' + it.ebay[0] + '/sch/i.html?_sacat=26395&_sop=12&mkcid=1&mkrid=' + it.ebay[1] + '&siteid=' + it.ebay[2] + '&campid=' + EPN + '&customid=banner&toolid=10001&mkevt=1';
        house.appendChild(el('strong', null, L.ebay)); house.appendChild(el('span', null, L.ebayS)); tag.textContent = L.ad + ' · eBay';
      } else {
        a.href = 'https://www.amazon.com/gp/bestsellers/beauty?tag=' + AMZ;
        house.appendChild(el('strong', null, L.amz)); house.appendChild(el('span', null, L.amzS)); tag.textContent = L.ad + ' · Amazon';
      }
      house.appendChild(el('em', null, L.shop + ' ›')); a.appendChild(house);
    }
    a.appendChild(tag); box.appendChild(a);
  }
  var css = '.pb{margin:12px auto;text-align:center;max-width:100%;min-width:0;overflow:hidden}.pb:empty{display:none}.pb-a{position:relative;display:inline-block;max-width:100%;text-decoration:none;border-radius:12px;overflow:hidden;vertical-align:top}'
    + '.pb-a img{display:block;width:100%;height:auto}.pb-tag{position:absolute;top:6px;inset-inline-start:6px;background:rgba(0,0,0,.62);color:#fff;font-size:11px;line-height:1.4;padding:1px 8px;border-radius:999px}'
    + '.pb-house{display:flex;flex-direction:column;justify-content:center;gap:4px;padding:26px 22px 16px;text-align:start;color:#fff;box-sizing:border-box}'
    + '.pb-house strong{font-size:20px;line-height:1.2}.pb-house span{font-size:14px;opacity:.92}.pb-house em{font-style:normal;font-weight:700;align-self:flex-start;background:#fff;border-radius:999px;padding:6px 14px;margin-top:6px;font-size:14px}'
    + '.pb-wide{width:728px;max-width:100%;min-height:110px}@media(max-width:760px){.pb-wide{width:100%;min-height:100px}.pb-a{display:block}}.pb-box{width:300px;min-height:250px}.pb-tall{width:300px;min-height:600px}'
    + '.pb-ebay{background:linear-gradient(135deg,#0064D2,#3665F3)}.pb-ebay em{color:#0064D2}.pb-amz{background:linear-gradient(135deg,#232F3E,#37475A)}.pb-amz em{color:#232F3E;background:#FF9900}';
  var st = el('style'); st.textContent = css; document.head.appendChild(st);
  var spots = [], lastKey = '';
  function key(it) { return it.aw ? it.aw.name : it.ebay ? 'ebay' : 'amz'; }
  function fill(root) {
    var r = region();
    (root || document).querySelectorAll('.pb:not([data-done])').forEach(function (box) {
      box.setAttribute('data-done', '1');
      var slot = box.getAttribute('data-slot') || 'wide', P = pool(slot, r); if (!P.length) return;
      var i = 0, t = 0; do { i = Math.floor(Math.random() * P.length); t++; } while (t < 12 && key(P[i]) === lastKey); lastKey = key(P[i]);
      var s = { box: box, slot: slot, P: P, i: i };
      render(box, P[s.i], slot); spots.push(s);
    });
  }
  function rotate() {
    spots.forEach(function (s) {
      if (!document.body.contains(s.box)) return;
      var rect = s.box.getBoundingClientRect(); if (rect.bottom < 0 || rect.top > innerHeight) return; // only rotate what is on screen
      var cur = s.P[s.i], n = s.i, tries = 0;
      do { n = Math.floor(Math.random() * s.P.length); tries++; } while (tries < 8 && (s.P[n] === cur || (s.P[n].aw && cur.aw && s.P[n].aw === cur.aw) || (s.P[n].ebay && cur.ebay) || (s.P[n].amz && cur.amz)));
      s.i = n; render(s.box, s.P[n], s.slot);
    });
  }
  window.ButyfyPB = { fill: fill, reset: function () { spots.length = 0; document.querySelectorAll('.pb[data-done]').forEach(function (b) { b.removeAttribute('data-done'); }); fill(); } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { fill(); }); else fill();
  setInterval(rotate, 12000);
})();
