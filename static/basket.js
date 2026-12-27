/* Butyfy "My basket": add products from any store, see the cheapest store in your country for each one,
   the total and what you save, then open each store to pay. No login: the basket stays in localStorage.
   Amazon: items whose Amazon link has an ASIN (/dp/XXXXXXXXXX) go into ONE Amazon cart with one click
   (Associates "add to cart" form, tag butyfy-20); the others open Amazon one by one. */
(function () {
  var KEY = 'butyfy-basket', TAG = 'butyfy-20';
  var LANG = (document.documentElement.lang || 'en').slice(0, 2);
  var TX = {
    en: { cartall: 'Add all {n} to one {s} cart', rest: 'The other products open one by one below.', onebyone: 'We can’t fill your {s} cart from here. Open each product below, tap “Add to cart” there, then check out once for everything.', ebaycart: 'Go to my eBay cart', addshort: 'Add', inb: 'In basket', seep: 'See price', noprice0: 'Amazon and some stores don’t share prices with us: you see the price on their site.', add: 'Add to basket', added: 'In basket ✓', nav: 'Basket', title: 'My basket', items: '{n} products', item1: '1 product',
      total: 'Total at the cheapest stores', save: 'You save {v} compared with the highest price we found for each product.',
      one: 'That is {v} less than buying everything at {s}.', noprice: '{n} more at Amazon or other stores that don’t share prices: you see the price there.',
      buy: 'Buy at {s}', see: 'See price at {s}', change: 'Store', remove: 'Remove', qty: 'Quantity', cheapest: 'Cheapest',
      amzcart: 'Add all {n} to one Amazon cart', amzone: 'Amazon opens one product at a time', empty: 'Your basket is empty. Tap “Add to basket” on any product, then come back here.',
      notsold: 'Not sold in your country yet', of: 'lowest of {n} stores', clear: 'Empty basket', tip: 'Tip: open each store, add the product to its cart and pay there. Prices can change; the store shows the final price.' },
    fr: { cartall: 'Ajouter les {n} au même panier {s}', rest: 'Les autres produits s’ouvrent un par un ci-dessous.', onebyone: 'Nous ne pouvons pas remplir votre panier {s} d’ici. Ouvrez chaque produit ci-dessous, touchez « Ajouter au panier », puis payez tout en une fois.', ebaycart: 'Voir mon panier eBay', addshort: 'Ajouter', inb: 'Au panier', seep: 'Voir le prix', noprice0: 'Amazon et certains magasins ne partagent pas leurs prix : vous les verrez sur leur site.', add: 'Ajouter au panier', added: 'Dans le panier ✓', nav: 'Panier', title: 'Mon panier', items: '{n} produits', item1: '1 produit',
      total: 'Total dans les magasins les moins chers', save: 'Vous économisez {v} par rapport au prix le plus élevé trouvé pour chaque produit.',
      one: 'C’est {v} de moins que de tout acheter chez {s}.', noprice: '{n} de plus chez Amazon ou d’autres magasins qui ne partagent pas leurs prix : vous verrez le prix sur leur site.',
      buy: 'Acheter chez {s}', see: 'Voir le prix chez {s}', change: 'Magasin', remove: 'Retirer', qty: 'Quantité', cheapest: 'Le moins cher',
      amzcart: 'Ajouter les {n} au même panier Amazon', amzone: 'Amazon s’ouvre produit par produit', empty: 'Votre panier est vide. Touchez « Ajouter au panier » sur un produit, puis revenez ici.',
      notsold: 'Pas encore vendu dans votre pays', of: 'le moins cher de {n} magasins', clear: 'Vider le panier', tip: 'Astuce : ouvrez chaque magasin, ajoutez le produit à son panier et payez sur place. Les prix peuvent changer ; le magasin affiche le prix final.' },
    es: { cartall: 'Añadir los {n} a un solo carrito de {s}', rest: 'Los demás productos se abren uno a uno abajo.', onebyone: 'No podemos llenar tu carrito de {s} desde aquí. Abre cada producto abajo, toca «Añadir al carrito» y paga todo de una vez.', ebaycart: 'Ir a mi carrito de eBay', addshort: 'Añadir', inb: 'En la cesta', seep: 'Ver precio', noprice0: 'Amazon y algunas tiendas no comparten sus precios: los verás en su web.', add: 'Añadir a la cesta', added: 'En la cesta ✓', nav: 'Cesta', title: 'Mi cesta', items: '{n} productos', item1: '1 producto',
      total: 'Total en las tiendas más baratas', save: 'Ahorras {v} frente al precio más alto que encontramos para cada producto.',
      one: 'Son {v} menos que comprarlo todo en {s}.', noprice: '{n} más en Amazon u otras tiendas que no comparten precios: verás el precio en su web.',
      buy: 'Comprar en {s}', see: 'Ver precio en {s}', change: 'Tienda', remove: 'Quitar', qty: 'Cantidad', cheapest: 'Más barato',
      amzcart: 'Añadir los {n} a un solo carrito de Amazon', amzone: 'Amazon se abre producto a producto', empty: 'Tu cesta está vacía. Toca «Añadir a la cesta» en cualquier producto y vuelve aquí.',
      notsold: 'Aún no se vende en tu país', of: 'el más barato de {n} tiendas', clear: 'Vaciar la cesta', tip: 'Consejo: abre cada tienda, añade el producto a su carrito y paga allí. Los precios pueden cambiar; la tienda muestra el precio final.' },
    de: { cartall: 'Alle {n} in einen {s}-Warenkorb', rest: 'Die übrigen Produkte öffnen sich unten einzeln.', onebyone: 'Wir können Ihren {s}-Warenkorb nicht von hier füllen. Öffnen Sie jedes Produkt unten, tippen Sie dort auf „In den Warenkorb“ und bezahlen Sie alles auf einmal.', ebaycart: 'Zu meinem eBay-Warenkorb', addshort: 'Hinzufügen', inb: 'Im Warenkorb', seep: 'Preis ansehen', noprice0: 'Amazon und einige Shops teilen ihre Preise nicht mit uns: Sie sehen den Preis dort.', add: 'In den Warenkorb', added: 'Im Warenkorb ✓', nav: 'Warenkorb', title: 'Mein Warenkorb', items: '{n} Produkte', item1: '1 Produkt',
      total: 'Summe bei den günstigsten Shops', save: 'Sie sparen {v} gegenüber dem höchsten Preis, den wir für jedes Produkt gefunden haben.',
      one: 'Das sind {v} weniger, als alles bei {s} zu kaufen.', noprice: '{n} weitere bei Amazon oder Shops, die keine Preise teilen: den Preis sehen Sie dort.',
      buy: 'Bei {s} kaufen', see: 'Preis bei {s} ansehen', change: 'Shop', remove: 'Entfernen', qty: 'Menge', cheapest: 'Günstigster',
      amzcart: 'Alle {n} in einen Amazon-Warenkorb', amzone: 'Amazon öffnet ein Produkt nach dem anderen', empty: 'Ihr Warenkorb ist leer. Tippen Sie bei einem Produkt auf „In den Warenkorb“ und kommen Sie hierher zurück.',
      notsold: 'In Ihrem Land noch nicht erhältlich', of: 'günstigster von {n} Shops', clear: 'Warenkorb leeren', tip: 'Tipp: Öffnen Sie jeden Shop, legen Sie das Produkt dort in den Warenkorb und bezahlen Sie dort. Preise können sich ändern; der Shop zeigt den Endpreis.' }
  };
  var T = TX[LANG] || TX.en;
  function F(s, o) { return s.replace(/\{(\w+)\}/g, function (m, k) { return o[k] != null ? o[k] : m; }); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function get() { try { var l = JSON.parse(localStorage.getItem(KEY) || '[]'); return Array.isArray(l) ? l : []; } catch (e) { return []; } }
  function put(l) { try { localStorage.setItem(KEY, JSON.stringify(l)); } catch (e) {} nav(); }
  function find(l, id) { for (var i = 0; i < l.length; i++) if (l[i].id === id) return i; return -1; }
  function has(id) { return find(get(), id) !== -1; }
  function ga(ev, id) { try { if (window.gtag) gtag('event', ev, { items: [{ item_id: id }] }); } catch (e) {} }

  // Buttons on cards and product pages
  function paint(b) {
    var st = b.getAttribute('data-store'), l = get(), i = find(l, b.getAttribute('data-id'));
    // Store buttons (product page "Where to buy"): on when the basket holds this product at this store.
    var on = st ? i !== -1 && l[i].s === st : i !== -1;
    var t = st ? (on ? '✓ ' + T.inb : '🛒 ' + T.addshort) : on ? T.added : '🛒 ' + T.add;
    // Only touch the DOM when something changed: the grid's MutationObserver would loop otherwise.
    if (b.getAttribute('aria-pressed') !== (on ? 'true' : 'false')) b.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (b.textContent !== t) b.textContent = t;
  }
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.xbasket'); if (!b) return;
    ev.preventDefault(); ev.stopPropagation();
    var id = b.getAttribute('data-id'), st = b.getAttribute('data-store'), l = get(), i = find(l, id);
    if (st) {  // add (or move) the product to this store; tap again to take it out
      if (i !== -1 && l[i].s === st) { l.splice(i, 1); ga('remove_from_cart', id); }
      else if (i !== -1) l[i].s = st;
      else { l.unshift({ id: id, q: 1, s: st }); ga('add_to_cart', id); }
    } else if (i === -1) { l.unshift({ id: id, q: 1 }); ga('add_to_cart', id); } else { l.splice(i, 1); ga('remove_from_cart', id); }
    put(l);
    [].forEach.call(document.querySelectorAll('.xbasket[data-id="' + id + '"]'), paint);
  }, true);
  function nav() {
    var n = document.querySelector('header nav'); if (!n) return;
    var a = document.getElementById('xbasketnav'), href = LANG === 'en' || !TX[LANG] ? '/basket.html' : '/' + LANG + '/basket.html';
    if (!a) { a = document.createElement('a'); a.id = 'xbasketnav'; a.href = href; n.insertBefore(a, n.querySelector('.langs') || null); }
    var c = get().reduce(function (s, x) { return s + (x.q || 1); }, 0);
    a.innerHTML = '🛒<span class="xl">&nbsp;' + esc(T.nav) + '</span>' + (c ? ' <b class="xbn">' + c + '</b>' : '');
    a.setAttribute('aria-label', T.nav + (c ? ' (' + c + ')' : ''));
  }
  nav();
  function decorate(root) {
    [].forEach.call((root || document).querySelectorAll('.xbasket'), paint);
    [].forEach.call((root || document).querySelectorAll('article.card'), function (c) {
      if (c.querySelector('.xbasket')) return;
      var a = c.querySelector('a[href^="/p/"]'); if (!a) return;
      var b = document.createElement('button'); b.type = 'button'; b.className = 'xbasket xbc';
      b.setAttribute('data-id', a.getAttribute('href').replace(/^\/p\//, '').replace(/\.html$/, ''));
      c.appendChild(b); paint(b);
    });
  }
  decorate();
  var g = document.getElementById('grid');
  if (g && window.MutationObserver) new MutationObserver(function () { decorate(g); }).observe(g, { childList: true, subtree: true });

  // Basket page
  var box = document.getElementById('basket'); if (!box) return;
  var RG = window.butyfyRegion || 'US', money = window.butyfyMoney || function (n) { return n.toFixed(2); };
  var AMZ = { US: 'www.amazon.com', CA: 'www.amazon.ca', UK: 'www.amazon.co.uk', IE: 'www.amazon.co.uk', DE: 'www.amazon.de', FR: 'www.amazon.fr',
    ES: 'www.amazon.es', IT: 'www.amazon.it', NL: 'www.amazon.nl', EU: 'www.amazon.de' };
  function asin(url) { var m = /amazon\.[a-z.]+\/(?:[^?#]*\/)?(?:dp|gp\/product)\/([A-Z0-9]{10})/i.exec(url || ''); return m ? m[1].toUpperCase() : null; }
  // Same tie-break as the product cards (src/index.html STORE_RANK): equal prices -> the bigger store first.
  var STORE_RANK = ['Celixi', 'Amazon', 'Amazon.ae', 'Amazon.sa', 'Amazon.eg', 'eBay', 'Walmart', 'Walmart.ca', 'Target', 'Sephora', 'Ulta', 'Lookfantastic', 'Cult Beauty', 'Boots', 'Superdrug', 'Notino', 'Douglas', 'Flaconi', 'bol', 'noon', 'Jumia', 'Miswag', 'iHerb'];
  function storeRank(s) { var i = STORE_RANK.indexOf(s); return i < 0 ? 99 : i; }
  // Emad 2026-12-16: on equal prices, stores that pay us (Amazon tag, eBay Partner Network, Awin, Sovrn, Celixi) go first.
  function earns(o) { return /awin1\.com|[?&]campid=|[?&]tag=butyfy|sovrn\.co|celixi\.com/i.test(o.url || '') ? 1 : 0; }
  function isAmazon(s) { return /^amazon/i.test(s || ''); }
  var DATA = null;
  function offers(p, d) {
    var q = encodeURIComponent(p.brand + ' ' + p.name).replace(/[!'()*]/g, function (c) { return '%' + c.charCodeAt(0).toString(16).toUpperCase(); }).replace(/%20/g, '+');
    return ((p.o || {})[RG] || []).map(function (x) {
      if (x && typeof x === 'object' && !Array.isArray(x)) return { source: x.source, price: x.price == null ? null : x.price, url: x.url };
      var st = d.stores[Array.isArray(x) ? x[0] : x];
      return { source: st[0], price: Array.isArray(x) ? x[1] : null, url: st[1].replace('{q}', q) };
    }).filter(function (o) { return o.url; })
      // One entry per store: a priced offer beats a plain store link for the same store.
      .sort(function (a, b) { return (a.price == null) - (b.price == null); })
      .filter(function (o, i, all) { for (var j = 0; j < i; j++) if (all[j].source === o.source) return false; return true; });
  }
  // Emad 2026-12-16: the other stores' prices under each item, dimmed but clickable; frame colour by price rank.
  function alts(r) {
    var others = r.priced.concat(r.os.filter(function (o) { return o.price == null; })).filter(function (o) { return o !== r.pick; });
    if (!others.length) return '';
    return '<div class="balt">' + others.map(function (o) {
      var k = r.priced.indexOf(o);
      return '<a class="bchip' + (k >= 0 && k < 5 ? ' pr' + (k + 1) : '') + '" href="' + esc(o.url) + '" target="_blank" rel="sponsored noopener">' + esc(o.source)
        + ' <small>' + esc(o.price != null ? money(o.price) : T.seep) + '</small></a>';
    }).join('') + '</div>';
  }
  // Emad 2026-12-27: one button per store that opens the store with every chosen product already in ONE cart,
  // where the store allows it from an outside link:
  //  - Amazon: Associates "add to cart" form (ASIN.n / Quantity.n / AssociateTag), needs ASINs in our links.
  //  - Walmart: walmart.com/sc/cart/addToCart?items=ID|QTY,... (Walmart's documented add-to-cart link, walmart.io/docs/atc).
  //  - eBay and the rest: no public link can fill their cart, so items open one by one (each with our tracking),
  //    the shopper taps "Add to cart" on each and checks out once; eBay gets a "Go to my eBay cart" link.
  function wmId(url) { var m = /walmart\.com\/ip\/(?:[^?#]*\/)?(\d{5,})/i.exec(url || ''); return m ? m[1] : null; }
  function cartBox(key, rs) {
    if (rs.length < 2 || !key) return '';
    var withAsin = isAmazon(key) ? rs.filter(function (r) { return asin(r.pick.url); }) : [];
    if (withAsin.length > 1) {
      // amazon.com in every region: our tag (butyfy-20) is a US tag and earns abroad through Amazon Global Earning;
      // on amazon.co.uk, .de etc. it would not be credited. Product links use amazon.com too.
      var u = 'https://' + AMZ.US + '/gp/aws/cart/add.html?AssociateTag=' + TAG;
      withAsin.forEach(function (r, i) { u += '&ASIN.' + (i + 1) + '=' + asin(r.pick.url) + '&Quantity.' + (i + 1) + '=' + r.q; });
      return '<a class="xbtn bamz bcart" data-store="Amazon" href="' + esc(u) + '" target="_blank" rel="sponsored noopener" data-amz="1">🛒 ' + esc(F(T.amzcart, { n: withAsin.length })) + '</a>'
        + (withAsin.length < rs.length ? '<p class="bnote">' + esc(T.rest) + '</p>' : '');
    }
    var wm = key === 'Walmart' ? rs.filter(function (r) { return wmId(r.pick.url); }) : [];
    if (wm.length > 1) {
      var w = 'https://www.walmart.com/sc/cart/addToCart?items=' + wm.map(function (r) { return wmId(r.pick.url) + (r.q > 1 ? '|' + r.q : ''); }).join(',');
      return '<a class="xbtn bcart bwm" data-store="Walmart" href="' + esc(w) + '" target="_blank" rel="sponsored noopener" data-cart="Walmart">🛒 ' + esc(F(T.cartall, { n: wm.length, s: 'Walmart' })) + '</a>'
        + (wm.length < rs.length ? '<p class="bnote">' + esc(T.rest) + '</p>' : '');
    }
    var h = '<p class="bnote bsteps">' + esc(F(T.onebyone, { s: key })) + '</p>';
    if (/^eBay/.test(key)) {
      var host = ((/^https?:\/\/(?:www\.)?(ebay\.[a-z.]+)\//i.exec(rs[0].pick.url || '') || [])[1]) || 'ebay.com';
      h += '<a class="bcartlink" href="https://cart.' + esc(host) + '/" target="_blank" rel="noopener">' + esc(T.ebaycart) + ' →</a>';
    }
    return h;
  }
  function render() {
    var l = get(), d = DATA, by = {};
    d.products.forEach(function (p) { by[p.id] = p; });
    var rows = [], groups = {}, order = [], total = 0, save = 0, unpriced = 0, count = 0;
    l.forEach(function (it) {
      var p = by[it.id]; if (!p) return;
      var os = offers(p, d), q = Math.max(1, it.q || 1);
      var priced = os.filter(function (o) { return o.price != null; }).sort(function (a, b) { return a.price - b.price || earns(b) - earns(a) || storeRank(a.source) - storeRank(b.source); });
      var pick = (it.s && os.filter(function (o) { return o.source === it.s; })[0]) || priced[0] || os.filter(function (o) { return isAmazon(o.source); })[0] || os[0] || null;
      var r = { it: it, p: p, os: os, priced: priced, pick: pick, q: q };
      rows.push(r); count += q;
      var key = pick ? pick.source : '';
      if (!groups[key]) { groups[key] = []; order.push(key); }
      groups[key].push(r);
      if (pick && pick.price != null) {
        total += pick.price * q;
        if (priced.length > 1) save += (priced[priced.length - 1].price - pick.price) * q;
      } else if (pick) unpriced += q;
    });
    if (!rows.length) { box.innerHTML = ''; document.getElementById('basket-empty').hidden = false; return; }
    document.getElementById('basket-empty').hidden = true;
    // Compare with buying everything (priced) at one store that has a price for all of them.
    var single = null, pricedRows = rows.filter(function (r) { return r.pick && r.pick.price != null; });
    if (pricedRows.length > 1) {
      var stores = {};
      pricedRows.forEach(function (r, i) { r.priced.forEach(function (o) { (stores[o.source] = stores[o.source] || {})[i] = o.price * r.q; }); });
      Object.keys(stores).forEach(function (s) {
        var v = stores[s], ks = Object.keys(v); if (ks.length !== pricedRows.length) return;
        var t = ks.reduce(function (a, k) { return a + v[k]; }, 0);
        if (t - total > 0.005 && (!single || t < single[1])) single = [s, t];
      });
    }
    // Groups with a price first, cheapest store first; Amazon and stores without prices after.
    order.sort(function (a, b) {
      var pa = groups[a].some(function (r) { return r.pick && r.pick.price != null; }), pb = groups[b].some(function (r) { return r.pick && r.pick.price != null; });
      return (pb - pa) || groups[b].length - groups[a].length;
    });
    var h = '<div class="bsum"><p class="bcount">' + esc(count === 1 ? T.item1 : F(T.items, { n: count })) + '</p>';
    if (total > 0) h += '<p class="btotal"><span>' + esc(T.total) + '</span> <strong>' + esc(money(total)) + '</strong></p>';
    if (save > 0.005) h += '<p class="bsave">' + esc(F(T.save, { v: money(save) })) + '</p>';
    if (single) h += '<p class="bsave">' + esc(F(T.one, { v: money(single[1] - total), s: single[0] })) + '</p>';
    if (unpriced) h += '<p class="bnote">' + esc(total > 0 ? F(T.noprice, { n: unpriced }) : T.noprice0) + '</p>';
    h += '</div>';
    order.forEach(function (key) {
      var rs = groups[key], gt = 0, gp = false;
      rs.forEach(function (r) { if (r.pick && r.pick.price != null) { gt += r.pick.price * r.q; gp = true; } });
      h += '<section class="bgroup"><h2><span>' + esc(key || T.notsold) + '</span>' + (gp ? '<strong>' + esc(money(gt)) + '</strong>' : '') + '</h2>';
      h += cartBox(key, rs);
      rs.forEach(function (r) {
        var p = r.p, o = r.pick, idx = l.indexOf(r.it);
        var sel = r.os.length > 1 ? '<label class="bstore">' + esc(T.change) + ' <select data-i="' + idx + '">' + r.os.map(function (x) {
          return '<option value="' + esc(x.source) + '"' + (o && x.source === o.source ? ' selected' : '') + '>' + esc(x.source) + (x.price != null ? ' · ' + esc(money(x.price)) : '') + (r.priced[0] && x === r.priced[0] ? ' · ' + esc(T.cheapest) : '') + '</option>';
        }).join('') + '</select></label>' : '';
        h += '<div class="bitem"><a class="bpic" href="/p/' + esc(p.id) + '.html">' + (p.image ? '<img src="' + esc(p.image) + '" alt="" loading="lazy">' : '<span>' + esc(p.brand.charAt(0)) + '</span>') + '</a>'
          + '<div class="binfo"><span class="xbrand">' + esc(p.brand) + '</span><a class="xname" href="/p/' + esc(p.id) + '.html">' + esc(p.name) + '</a>'
          + (o && o.price != null ? '<span class="bprice"><strong>' + esc(money(o.price * r.q)) + '</strong>' + (r.q > 1 ? ' (' + r.q + ' × ' + esc(money(o.price)) + ')' : '') + (r.priced.length > 1 && o === r.priced[0] ? ' · ' + esc(F(T.of, { n: r.priced.length })) : '') + '</span>' : '')
          + '<div class="bctl"><span class="bqty" role="group" aria-label="' + esc(T.qty) + '"><button type="button" data-i="' + idx + '" data-d="-1" aria-label="−">−</button><b>' + r.q + '</b><button type="button" data-i="' + idx + '" data-d="1" aria-label="+">+</button></span>'
          + sel + '<button type="button" class="brm" data-i="' + idx + '">' + esc(T.remove) + '</button></div>'
          + (o ? '<a class="bgo" data-store="' + esc(o.source) + '" href="' + esc(o.url) + '" target="_blank" rel="sponsored noopener">' + esc(F(o.price != null ? T.buy : T.see, { s: o.source })) + ' →</a>' : '<span class="bnote">' + esc(T.notsold) + '</span>')
          + alts(r)
          + '</div></div>';
      });
      h += '</section>';
    });
    h += '<p class="bnote">' + esc(T.tip) + '</p><button type="button" class="call bclear">' + esc(T.clear) + '</button>';
    box.innerHTML = h;
  }
  box.addEventListener('click', function (ev) {
    var t = ev.target, l = get(), i = +t.getAttribute('data-i');
    if (t.closest('.bcart')) { try { if (window.gtag) gtag('event', 'begin_checkout', { store: t.closest('.bcart').getAttribute('data-store') }); } catch (e) {} return; }
    if (t.classList.contains('bclear')) { put([]); render(); return; }
    if (!l[i]) return;
    if (t.getAttribute('data-d')) { l[i].q = Math.max(1, Math.min(20, (l[i].q || 1) + +t.getAttribute('data-d'))); put(l); render(); }
    else if (t.classList.contains('brm')) { ga('remove_from_cart', l[i].id); l.splice(i, 1); put(l); render(); }
  });
  box.addEventListener('change', function (ev) {
    var t = ev.target, l = get(), i = +t.getAttribute('data-i');
    if (t.tagName === 'SELECT' && l[i]) { l[i].s = t.value; put(l); render(); }
  });
  if (!get().length) { document.getElementById('basket-empty').hidden = false; return; }
  fetch('/data/products.json').then(function (r) { return r.json(); }).then(function (d) { DATA = d; render(); });
})();
