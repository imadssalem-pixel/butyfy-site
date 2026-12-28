/* Butyfy cookie banner and "Cookie settings" footer link. Loaded only for UK and Europe visitors by static/tags.js. */
(function () {
  var B = window.butyfyConsent; if (!B) return;
  var TXT = {
    en: { t: 'Your cookie choice', p: 'We would like to use cookies to count visits, show ads and earn commission from stores. The site works the same if you say no.', more: 'Privacy & cookies', yes: 'Accept all', no: 'Reject all', pick: 'Choose', save: 'Save my choice', need: 'Needed for the site (always on)', stats: 'Visit statistics (Google Analytics)', ads: 'Ads and store commissions (Google AdSense, Skimlinks, partner banners)', link: 'Cookie settings' },
    fr: { t: 'Votre choix de cookies', p: 'Nous aimerions utiliser des cookies pour compter les visites, afficher des publicités et toucher une commission des magasins. Le site fonctionne de la même façon si vous refusez.', more: 'Confidentialité et cookies', yes: 'Tout accepter', no: 'Tout refuser', pick: 'Choisir', save: 'Enregistrer mon choix', need: 'Nécessaires au site (toujours actifs)', stats: 'Statistiques de visite (Google Analytics)', ads: 'Publicité et commissions des magasins (Google AdSense, Skimlinks, bannières partenaires)', link: 'Paramètres des cookies' },
    es: { t: 'Tu elección de cookies', p: 'Nos gustaría usar cookies para contar visitas, mostrar anuncios y ganar una comisión de las tiendas. El sitio funciona igual si dices que no.', more: 'Privacidad y cookies', yes: 'Aceptar todo', no: 'Rechazar todo', pick: 'Elegir', save: 'Guardar mi elección', need: 'Necesarias para el sitio (siempre activas)', stats: 'Estadísticas de visitas (Google Analytics)', ads: 'Anuncios y comisiones de tiendas (Google AdSense, Skimlinks, banners de socios)', link: 'Configuración de cookies' },
    de: { t: 'Deine Cookie-Auswahl', p: 'Wir möchten Cookies verwenden, um Besuche zu zählen, Werbung zu zeigen und Provisionen von Shops zu erhalten. Die Website funktioniert genauso, wenn du ablehnst.', more: 'Datenschutz und Cookies', yes: 'Alle akzeptieren', no: 'Alle ablehnen', pick: 'Auswählen', save: 'Auswahl speichern', need: 'Für die Website nötig (immer aktiv)', stats: 'Besuchsstatistik (Google Analytics)', ads: 'Werbung und Shop-Provisionen (Google AdSense, Skimlinks, Partnerbanner)', link: 'Cookie-Einstellungen' }
  };
  var lang = (document.documentElement.lang || 'en').slice(0, 2), L = TXT[lang] || TXT.en, box = null, back = null;
  function el(t, c, x) { var n = document.createElement(t); if (c) n.className = c; if (x) n.textContent = x; return n; }
  function btn(x, f, c) { var b = el('button', c, x); b.type = 'button'; b.addEventListener('click', f); return b; }

  function dropCookies(re) {
    document.cookie.split(';').forEach(function (x) {
      var n = x.split('=')[0].trim(); if (!re.test(n)) return;
      ['', '; domain=' + location.hostname, '; domain=.' + location.hostname.replace(/^www\./, '')].forEach(function (d) { document.cookie = n + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/' + d; });
    });
  }
  function decide(stats, ads) {
    var old = B.get(); B.set(stats, ads); close();
    var offStats = old && old.stats && !stats, offAds = old && old.ads && !ads;
    if (offStats) dropCookies(/^_g(a|id|at)/);
    if (offAds) dropCookies(/^(__gads|__gpi|__eoi|_gcl|_?skim)/i);
    if (offStats || offAds) location.reload(); // scripts already running can only be stopped by a fresh page
    else if (ads && window.ButyfyPB && !(old && old.ads)) ButyfyPB.reset();
  }
  function close() { if (box) { box.remove(); box = null; } if (back && document.contains(back)) back.focus(); back = null; }
  function check(name, x, on, fixed) {
    var l = el('label'), i = el('input'); i.type = 'checkbox'; i.name = name; i.checked = on; i.disabled = !!fixed;
    l.appendChild(i); l.appendChild(el('span', null, x)); l.input = i; return l;
  }
  function options(focus) {
    var c = B.get() || {}, set = el('div', 'ck-opts'), s = check('stats', L.stats, !!c.stats), a = check('ads', L.ads, !!c.ads);
    set.appendChild(check('need', L.need, true, true)); set.appendChild(s); set.appendChild(a);
    box.insertBefore(set, box.lastChild);
    var p = box.querySelector('.ck-pick'); p.replaceWith(btn(L.save, function () { decide(s.input.checked, a.input.checked); }, 'ck-pick'));
    if (focus) s.input.focus();
  }
  function open(full) {
    if (box) return;
    box = el('section', 'ck'); box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', L.t);
    box.appendChild(el('strong', null, L.t));
    var p = el('p', null, L.p + ' '), a = el('a', null, L.more); a.href = (TXT[lang] && lang !== 'en' ? '/' + lang : '') + '/privacy.html#cookies'; p.appendChild(a); box.appendChild(p);
    var row = el('div', 'ck-row');
    row.appendChild(btn(L.no, function () { decide(0, 0); })); row.appendChild(btn(L.yes, function () { decide(1, 1); }));
    row.appendChild(btn(L.pick, function () { options(true); }, 'ck-pick'));
    box.appendChild(row);
    if (full) options(true);
    // First in the page, so keyboard and screen reader users reach it first.
    document.body.insertBefore(box, document.body.firstChild);
    if (full) box.querySelector('[name=stats]').focus();
  }

  var st = el('style'); st.textContent = '.ck{position:fixed;z-index:70;left:16px;bottom:max(16px,env(safe-area-inset-bottom,0px));width:min(440px,calc(100vw - 32px));max-height:calc(100vh - 32px);overflow:auto;box-sizing:border-box;padding:16px;border-radius:16px;background:var(--surface,#fff);color:var(--ink,#17162B);border:1px solid var(--line,#E3E4EE);box-shadow:0 8px 32px rgba(0,0,0,.22);font-size:14px;line-height:1.45;text-align:start}'
    + '.ck strong{font-size:16px}.ck p{margin:4px 0 12px}.ck a{color:inherit;text-decoration:underline}.ck-row{display:flex;flex-wrap:wrap;gap:8px}'
    + '.ck button{flex:1 1 130px;min-height:44px;padding:0 14px;border-radius:10px;border:1px solid var(--accent,#C42563);background:var(--accent,#C42563);color:var(--accent-ink,#fff);font:inherit;font-weight:600;cursor:pointer}'
    + '.ck button.ck-pick{flex-basis:100%;background:transparent;border-color:var(--line,#E3E4EE);color:inherit}'
    + '.ck-opts{display:grid;gap:4px;margin-bottom:12px}.ck label{display:flex;gap:10px;align-items:center;min-height:40px;cursor:pointer}.ck input{width:20px;height:20px;flex:none;margin:0;accent-color:var(--accent,#C42563)}'
    + '@media(max-width:480px){.ck{left:8px;right:8px;width:auto;bottom:max(8px,env(safe-area-inset-bottom,0px));padding:14px}}@media print{.ck{display:none}}';
  document.head.appendChild(st);
  var nav = document.querySelector('nav[aria-label="Footer"]');
  if (nav) {
    var link = el('a', null, L.link); link.href = '#cookie-settings'; link.setAttribute('role', 'button');
    link.addEventListener('click', function (e) { e.preventDefault(); if (box) close(); back = link; open(true); });
    nav.appendChild(link);
  }
  if (!B.get()) open(false);
})();
