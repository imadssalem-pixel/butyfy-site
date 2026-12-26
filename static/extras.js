/* Butyfy extras: prices in the visitor's region on tiles, price-history region, saved list (hearts). No login: saved items stay in localStorage. */
(function () {
  var CUR = { US: ['USD', 'en-US'], UK: ['GBP', 'en-GB'], DE: ['EUR', 'de-DE'], FR: ['EUR', 'fr-FR'], ES: ['EUR', 'es-ES'], IT: ['EUR', 'it-IT'], NL: ['EUR', 'nl-NL'], IE: ['EUR', 'en-IE'], EU: ['EUR', 'de-DE'], CA: ['CAD', 'en-CA'] };
  function region() {
    var tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
    var EUC = { 'Europe/Berlin': 'DE', 'Europe/Busingen': 'DE', 'Europe/Paris': 'FR', 'Europe/Madrid': 'ES', 'Atlantic/Canary': 'ES', 'Africa/Ceuta': 'ES', 'Europe/Rome': 'IT', 'Europe/Amsterdam': 'NL', 'Europe/Dublin': 'IE' };
    var r = EUC[tz] || (tz === 'Europe/London' || tz === 'Europe/Belfast' ? 'UK' : tz.indexOf('Europe/') === 0 ? 'EU' :
      /^America\/(Toronto|Vancouver|Edmonton|Winnipeg|Halifax|St_Johns|Regina|Montreal|Moncton|Glace_Bay|Goose_Bay|Whitehorse|Yellowknife|Iqaluit|Dawson_Creek|Fort_Nelson|Swift_Current|Rankin_Inlet|Resolute|Cambridge_Bay|Inuvik|Atikokan|Creston|Dawson)$/.test(tz) ? 'CA' : 'US');
    try { var s = localStorage.getItem('butyfy-region'); if (s && CUR[s]) r = s; } catch (e) {}
    return r;
  }
  var RG = region();
  window.butyfyRegion = RG;
  function money(n, rg) { var c = CUR[rg || RG] || CUR.US; try { return new Intl.NumberFormat(c[1], { style: 'currency', currency: c[0] }).format(n); } catch (e) { return c[0] + ' ' + n; } }
  window.butyfyMoney = money;
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  // Tiles on extra pages: show the price for the visitor's region.
  function regionPrice(pm) {
    if (pm[RG]) return pm[RG];
    return null;
  }
  [].forEach.call(document.querySelectorAll('.xtile[data-pr]'), function (t) {
    var pm = {}; try { pm = JSON.parse(t.getAttribute('data-pr')); } catch (e) {}
    var only = t.getAttribute('data-only'); if (only && only !== RG) { t.hidden = true; return; }
    var v = regionPrice(pm), bp = t.querySelector('.bp');
    if (bp) bp.innerHTML = v ? '<strong>' + esc(money(v[0])) + '</strong> at ' + esc(v[1]) : '<span style="color:var(--muted)">See prices</span>';
    t._price = v ? v[0] : null;
  });
  [].forEach.call(document.querySelectorAll('[data-max]'), function (box) {
    var max = +box.getAttribute('data-max'), tiles = box.querySelectorAll('.xtile'), keep = 0;
    [].forEach.call(tiles, function (t) { if (t._price != null && t._price <= max) keep++; });
    if (keep >= 4) [].forEach.call(tiles, function (t) { if (!(t._price != null && t._price <= max)) t.hidden = true; });
  });
  var empty = document.querySelector('.xempty');
  if (empty) { var shown = document.querySelectorAll('.xtile[data-only]:not([hidden])').length; if (!shown) empty.hidden = false; }
  // Price history on product pages: the visitor's region (else US, else the first one).
  ['xhistory', 'xtop'].forEach(function (bid) {
    var hb = document.getElementById(bid); if (!hb || !hb.children.length) return;
    var pick = hb.querySelector('[data-hregion="' + RG + '"]') || hb.querySelector('[data-hregion="US"]') || hb.firstElementChild;
    [].forEach.call(hb.children, function (x) { if (x !== pick) x.hidden = true; });
  });
  // Price history range tabs (3M / 6M / 1Y)
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.xtabs button'); if (!b) return;
    var box = b.closest('.xhist'), r = b.getAttribute('data-r');
    [].forEach.call(box.querySelectorAll('.xtabs button'), function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
    [].forEach.call(box.querySelectorAll('[data-rv]'), function (x) { x.hidden = x.getAttribute('data-rv') !== r; });
  });
  // Store list: sort by price or total with delivery, filter free / fast delivery and free returns
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.xsort button'); if (!b) return;
    var bar = b.closest('.xsort'), ul = bar.nextElementSibling; if (!ul) return;
    if (b.hasAttribute('data-sort')) {
      [].forEach.call(bar.querySelectorAll('[data-sort]'), function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      var key = b.getAttribute('data-sort') === 't' ? 'data-t' : 'data-p';
      var lis = [].slice.call(ul.children);
      lis.sort(function (a, c) {
        var va = a.getAttribute(key), vc = c.getAttribute(key);
        va = va === null || va === '' ? Infinity : +va; vc = vc === null || vc === '' ? Infinity : +vc;
        return va - vc || (+(a.getAttribute('data-p') || 1e9) - +(c.getAttribute('data-p') || 1e9));
      });
      lis.forEach(function (li) { ul.appendChild(li); });
    } else {
      b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
      var on = [].map.call(bar.querySelectorAll('[data-f][aria-pressed="true"]'), function (x) { return x.getAttribute('data-f'); });
      [].forEach.call(ul.children, function (li) { li.hidden = on.some(function (f) { return !li.hasAttribute('data-' + f); }); });
    }
  });
  // "Top 10 in this category": lowest price in the visitor's region
  [].forEach.call(document.querySelectorAll('.xtop10 .tf[data-pr]'), function (t) {
    var pm = {}; try { pm = JSON.parse(t.getAttribute('data-pr')); } catch (e) {}
    t.textContent = pm[RG] != null ? 'from ' + money(pm[RG]) : '';
  });

  // Saved list
  var KEY = 'butyfy-saved';
  function saved() { try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { return []; } }
  function save(list) { try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {} navCount(); }
  function isSaved(id) { return saved().indexOf(id) !== -1; }
  function toggle(id) { var l = saved(), i = l.indexOf(id); if (i === -1) l.unshift(id); else l.splice(i, 1); save(l); try { if (window.gtag) gtag('event', i === -1 ? 'save_product' : 'unsave_product', { item_id: id }); } catch (e) {} return i === -1; }
  function paint(b) { var on = isSaved(b.getAttribute('data-id')); b.setAttribute('aria-pressed', on ? 'true' : 'false'); b.firstChild.nodeValue = on ? '♥ ' : '♡ '; var s = b.querySelector('span'); if (s) s.textContent = on ? (b.getAttribute('data-saved') || 'Saved') : (b.getAttribute('data-save') || 'Save'); b.setAttribute('aria-label', on ? 'Remove from saved' : 'Save this product'); }
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.xheart'); if (!b) return;
    ev.preventDefault(); ev.stopPropagation(); toggle(b.getAttribute('data-id'));
    [].forEach.call(document.querySelectorAll('.xheart[data-id="' + b.getAttribute('data-id') + '"]'), paint);
  }, true);
  function navCount() {
    var nav = document.querySelector('header nav'); if (!nav) return;
    var a = document.getElementById('xsavednav');
    if (!a) { a = document.createElement('a'); a.id = 'xsavednav'; a.href = '/saved.html'; var langs = nav.querySelector('.langs'); nav.insertBefore(a, langs || null); }
    var n = saved().length; a.innerHTML = '♡<span class="xl">&nbsp;Saved</span>' + (n ? ' (' + n + ')' : ''); a.setAttribute('aria-label', 'Saved products' + (n ? ' (' + n + ')' : ''));
  }
  navCount();
  function decorate(root) {
    [].forEach.call((root || document).querySelectorAll('.xheart'), paint);
    [].forEach.call((root || document).querySelectorAll('article.card'), function (c) {
      if (c.querySelector('.xheart')) return;
      var a = c.querySelector('a[href^="/p/"]'), pic = c.querySelector('.pic'); if (!a || !pic) return;
      var id = a.getAttribute('href').replace(/^\/p\//, '').replace(/\.html$/, '');
      var b = document.createElement('button'); b.type = 'button'; b.className = 'xheart xcard'; b.setAttribute('data-id', id);
      b.appendChild(document.createTextNode('♡ ')); pic.style.position = 'relative'; pic.appendChild(b); paint(b);
    });
  }
  decorate(); window.butyfyDecorate = decorate;
  var g = document.getElementById('grid');
  if (g && window.MutationObserver) new MutationObserver(function () { decorate(g); }).observe(g, { childList: true, subtree: true });

  // Saved page
  var box = document.getElementById('saved');
  if (box) {
    var ids = saved();
    if (!ids.length) { document.getElementById('saved-empty').hidden = false; return; }
    fetch('/data/products.json').then(function (r) { return r.json(); }).then(function (d) {
      var by = {}; d.products.forEach(function (p) { by[p.id] = p; });
      ids.forEach(function (id) {
        var p = by[id]; if (!p) return;
        var best = null;
        ((p.o || {})[RG] || []).forEach(function (o) {
          var pr = null, src = null;
          if (Array.isArray(o)) { pr = o[1]; src = d.stores[o[0]][0]; } else if (o && typeof o === 'object' && o.price != null) { pr = o.price; src = o.source; }
          if (pr != null && (!best || pr < best[0])) best = [pr, src];
        });
        var a = document.createElement('a'); a.className = 'xtile'; a.href = '/p/' + id + '.html';
        a.innerHTML = '<span class="xpic">' + (p.image ? '<img src="' + esc(p.image) + '" alt="" loading="lazy">' : '<span class="ini">' + esc(p.brand.charAt(0)) + '</span>') + '</span>'
          + '<span class="xbrand">' + esc(p.brand) + '</span><span class="xname">' + esc(p.name) + '</span>'
          + '<span class="bp">' + (best ? '<strong>' + esc(money(best[0])) + '</strong> at ' + esc(best[1]) : '<span style="color:var(--muted)">See prices</span>') + '</span>'
          + '<button type="button" class="xheart" data-id="' + esc(id) + '">♡ <span>Save</span></button>';
        box.appendChild(a);
      });
      decorate(box);
    });
  }
  // Coupons: show the visitor's country first; copy a code with one tap.
  var cps = document.querySelectorAll('[data-rg]');
  if (cps.length) {
    var hid = 0;
    cps.forEach(function (el) { var rgs = (el.getAttribute('data-rg') || '').split(' '); if (rgs[0] && rgs.indexOf(RG) < 0) { el.hidden = true; if (!el.classList.contains('cplat')) hid++; } });
    var none = document.querySelector('.cnone'), all = document.querySelector('.call');
    if (none && !document.querySelector('.cgroup:not([hidden])')) none.hidden = false;
    if (all && hid) { all.hidden = false; all.addEventListener('click', function () { document.querySelectorAll('.coupon[hidden],.cgroup[hidden]').forEach(function (el) { el.hidden = false; }); all.hidden = true; if (none) none.hidden = true; }); }
    if (!document.querySelector('.cplat:not([hidden])')) { var us = document.querySelector('.cplat[data-rg="US"]'); if (us) us.hidden = false; }
  }
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.ccopy'); if (!b) return;
    var c = b.getAttribute('data-code'), done = function () { b.textContent = b.getAttribute('data-done') || 'Copied'; };
    try { navigator.clipboard.writeText(c).then(done, done); } catch (e) { done(); }
  });

  // Clicks out to stores (the clicks that earn commission): sent to Google Analytics as "store_click", and visible
  // to Google Tag Manager as a custom event of the same name. No personal data, only store, product and place.
  function storeOf(a) {
    if (a.getAttribute('data-store')) return a.getAttribute('data-store');
    var tag = a.querySelector('.pb-tag'); if (tag) return tag.textContent.split(' · ').pop();
    var li = a.closest('.offers li'), b = li && li.querySelector('[data-store]'); if (b) return b.getAttribute('data-store');
    var s = li && a.querySelector('span'); if (s) return s.textContent;
    if (a.matches('.bchip') && a.firstChild) return a.firstChild.textContent.trim();
    return a.hostname.replace(/^www\./, '');
  }
  function placeOf(a) {
    return a.matches('.pb-a, .pban') ? 'banner' : a.matches('.bgo, .bchip, .bamz') ? 'basket' : a.closest('.coupon, .cplat') ? 'coupons'
      : a.closest('article.card') ? 'product_card' : /^\/p\//.test(location.pathname) ? 'product_page' : 'other';
  }
  function storeClick(ev) {
    if (ev.type === 'auxclick' && ev.button !== 1) return; // middle click opens a new tab too
    var a = ev.target.closest && ev.target.closest('a[rel~="sponsored"]'); if (!a || !window.gtag) return;
    try {
      var box = a.closest('article.card, .bitem'), link = box && box.querySelector('a[href*="/p/"]');
      var m = /\/p\/([^\/]+)\.html/.exec(link ? link.getAttribute('href') : a.matches('.pb-a, .pban') ? '' : location.pathname);
      var d = { store: storeOf(a), placement: placeOf(a), shop_region: (document.getElementById('region') || {}).value || RG };
      if (m) d.item_id = m[1];
      gtag('event', 'store_click', d);
    } catch (e) {}
  }
  document.addEventListener('click', storeClick, true);
  document.addEventListener('auxclick', storeClick, true);
})();
