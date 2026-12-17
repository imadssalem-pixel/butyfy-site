/* Butyfy price alerts (2026-12-16). Visitors sign up with only an email + password and stay logged in.
   Accounts and alerts live in Supabase (free tier); passwords are hashed by Supabase, never seen by Butyfy.
   The daily build (scripts/price_alerts.py) emails people when a price drops. Nothing opens on its own:
   the sign-in box shows only after a tap on a bell. __SB_URL__ / __SB_KEY__ are filled in by build_extras.py. */
(function () {
  var URL = '__SB_URL__', KEY = '__SB_KEY__';
  if (!URL || URL.indexOf('__') === 0) return;
  var LANG = (document.documentElement.lang || 'en').slice(0, 2);
  var TX = {
    en: { notify: 'Notify me', on: 'Alert on', set: 'Set a price alert', title: 'Get a price drop alert', sub: 'Enter your email and a password. We email you when this product gets cheaper. Free, stop anytime.',
      email: 'Email', pass: 'Password (6+ characters)', go: 'Notify me', forgot: 'Forgot password?', close: 'Close', mine: 'My alerts',
      done: 'Price alert set. We will email you when the price drops.', off: 'Price alert removed.', bad: 'Wrong password for this email. Try again or reset it.',
      short: 'The password needs at least 6 characters.', confirm: 'Check your inbox to confirm your email, then tap the bell again.', err: 'Something went wrong. Please try again.',
      sent: 'If this email has an account, a reset link is on its way.', need: 'Enter your email first.', privacy: 'We use your email only for price alerts.', newpass: 'New password', save: 'Save password', saved: 'Password saved.' },
    fr: { notify: 'M’alerter', on: 'Alerte active', set: 'Créer une alerte prix', title: 'Recevoir une alerte de baisse de prix', sub: 'Saisissez votre e-mail et un mot de passe. Nous vous écrivons quand ce produit baisse. Gratuit, arrêt à tout moment.',
      email: 'E-mail', pass: 'Mot de passe (6 caractères min.)', go: 'M’alerter', forgot: 'Mot de passe oublié ?', close: 'Fermer', mine: 'Mes alertes',
      done: 'Alerte créée. Nous vous écrirons quand le prix baissera.', off: 'Alerte supprimée.', bad: 'Mot de passe incorrect pour cet e-mail.',
      short: 'Le mot de passe doit faire au moins 6 caractères.', confirm: 'Confirmez votre e-mail via le lien reçu, puis touchez à nouveau la cloche.', err: 'Une erreur est survenue. Réessayez.',
      sent: 'Si ce compte existe, un lien de réinitialisation arrive.', need: 'Saisissez d’abord votre e-mail.', privacy: 'Votre e-mail sert uniquement aux alertes prix.', newpass: 'Nouveau mot de passe', save: 'Enregistrer', saved: 'Mot de passe enregistré.' },
    es: { notify: 'Avísame', on: 'Alerta activa', set: 'Crear alerta de precio', title: 'Recibe un aviso cuando baje el precio', sub: 'Escribe tu email y una contraseña. Te avisamos cuando este producto baje. Gratis, cancela cuando quieras.',
      email: 'Email', pass: 'Contraseña (mín. 6 caracteres)', go: 'Avísame', forgot: '¿Olvidaste la contraseña?', close: 'Cerrar', mine: 'Mis alertas',
      done: 'Alerta creada. Te escribiremos cuando baje el precio.', off: 'Alerta eliminada.', bad: 'Contraseña incorrecta para este email.',
      short: 'La contraseña necesita al menos 6 caracteres.', confirm: 'Confirma tu email con el enlace recibido y vuelve a tocar la campana.', err: 'Algo salió mal. Inténtalo de nuevo.',
      sent: 'Si existe la cuenta, te llega un enlace para cambiarla.', need: 'Escribe primero tu email.', privacy: 'Usamos tu email solo para avisos de precio.', newpass: 'Nueva contraseña', save: 'Guardar', saved: 'Contraseña guardada.' },
    de: { notify: 'Benachrichtigen', on: 'Alarm aktiv', set: 'Preisalarm setzen', title: 'Preisalarm per E-Mail', sub: 'E-Mail und Passwort eingeben. Wir schreiben dir, sobald das Produkt günstiger wird. Kostenlos, jederzeit abbestellbar.',
      email: 'E-Mail', pass: 'Passwort (mind. 6 Zeichen)', go: 'Benachrichtigen', forgot: 'Passwort vergessen?', close: 'Schließen', mine: 'Meine Alarme',
      done: 'Preisalarm gesetzt. Wir schreiben dir, wenn der Preis fällt.', off: 'Preisalarm entfernt.', bad: 'Falsches Passwort für diese E-Mail.',
      short: 'Das Passwort braucht mindestens 6 Zeichen.', confirm: 'Bitte bestätige deine E-Mail über den Link und tippe dann erneut auf die Glocke.', err: 'Etwas ist schiefgelaufen. Bitte erneut versuchen.',
      sent: 'Falls das Konto existiert, ist ein Link unterwegs.', need: 'Bitte zuerst die E-Mail eingeben.', privacy: 'Deine E-Mail nutzen wir nur für Preisalarme.', newpass: 'Neues Passwort', save: 'Speichern', saved: 'Passwort gespeichert.' }
  };
  var T = TX[LANG] || TX.en;
  var SKEY = 'butyfy-auth', AKEY = 'butyfy-alerts';
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function getS() { try { return JSON.parse(localStorage.getItem(SKEY) || 'null'); } catch (e) { return null; } }
  function setS(s) { try { if (s) localStorage.setItem(SKEY, JSON.stringify(s)); else { localStorage.removeItem(SKEY); localStorage.removeItem(AKEY); } } catch (e) {} }
  function mine() { try { return JSON.parse(localStorage.getItem(AKEY) || '[]'); } catch (e) { return []; } }
  function setMine(l) { try { localStorage.setItem(AKEY, JSON.stringify(l)); } catch (e) {} paintAll(); }
  function rg() { return window.butyfyRegion || 'US'; }
  function keep(d) { return { a: d.access_token, r: d.refresh_token, x: Date.now() + (d.expires_in || 3600) * 1000 - 60000, e: (d.user && d.user.email) || '' }; }

  function call(path, opt) {
    opt = opt || {};
    var h = { apikey: KEY, 'Content-Type': 'application/json' };
    if (opt.token) h.Authorization = 'Bearer ' + opt.token;
    if (opt.prefer) h.Prefer = opt.prefer;
    return fetch(URL + path, { method: opt.method || 'GET', headers: h, body: opt.body ? JSON.stringify(opt.body) : undefined })
      .then(function (r) { return r.text().then(function (t) { var j = null; try { j = t ? JSON.parse(t) : null; } catch (e) {} return { ok: r.ok, status: r.status, data: j }; }); });
  }
  function token() {
    var s = getS(); if (!s) return Promise.resolve(null);
    if (Date.now() < s.x) return Promise.resolve(s.a);
    return call('/auth/v1/token?grant_type=refresh_token', { method: 'POST', body: { refresh_token: s.r } }).then(function (r) {
      if (!r.ok || !r.data || !r.data.access_token) { setS(null); paintAll(); return null; }
      var n = keep(r.data); n.e = n.e || s.e; setS(n); return n.a;
    });
  }
  function load() {
    return token().then(function (t) {
      if (!t) return;
      return call('/rest/v1/price_alerts?select=product_id,region', { token: t }).then(function (r) {
        if (r.ok && r.data) setMine(r.data.map(function (a) { return a.product_id + '|' + a.region; }));
      });
    });
  }
  function has(id, region) { return mine().indexOf(id + '|' + region) !== -1; }

  function toast(msg) {
    var t = document.createElement('div'); t.className = 'xtoast'; t.setAttribute('role', 'status'); t.textContent = msg;
    document.body.appendChild(t); setTimeout(function () { t.remove(); }, 3800);
  }
  function track(ev, id) { try { if (window.gtag) gtag('event', ev, { item_id: id }); } catch (e) {} }

  function toggle(id, region, price) {
    return token().then(function (t) {
      if (!t) return false;
      if (has(id, region)) {
        return call('/rest/v1/price_alerts?product_id=eq.' + encodeURIComponent(id) + '&region=eq.' + encodeURIComponent(region), { method: 'DELETE', token: t }).then(function (r) {
          if (r.ok) { setMine(mine().filter(function (k) { return k !== id + '|' + region; })); toast(T.off); track('price_alert_off', id); } else toast(T.err);
          return true;
        });
      }
      var body = { product_id: id, region: region, lang: LANG, price_at: price === '' || price == null ? null : +price };
      return call('/rest/v1/price_alerts?on_conflict=user_id,product_id,region', { method: 'POST', token: t, body: body, prefer: 'resolution=merge-duplicates,return=minimal' }).then(function (r) {
        if (r.ok) { var l = mine(); l.push(id + '|' + region); setMine(l); toast(T.done); track('price_alert_on', id); } else toast(T.err);
        return true;
      });
    });
  }

  // Sign-in box (one form: new email = new account, known email = log in)
  var modal, pending = null;
  function box() {
    if (modal) return modal;
    modal = document.createElement('div'); modal.className = 'xmodal'; modal.hidden = true;
    modal.innerHTML = '<form novalidate><h2>' + esc(T.title) + '</h2><p>' + esc(T.sub) + '</p>'
      + '<input type="email" name="email" autocomplete="email" required placeholder="' + esc(T.email) + '" aria-label="' + esc(T.email) + '">'
      + '<input type="password" name="password" autocomplete="current-password" minlength="6" required placeholder="' + esc(T.pass) + '" aria-label="' + esc(T.pass) + '">'
      + '<p class="xerr" role="alert" hidden></p><button type="submit">🔔 ' + esc(T.go) + '</button>'
      + '<div class="xlinks"><button type="button" data-x="forgot">' + esc(T.forgot) + '</button><button type="button" data-x="close">' + esc(T.close) + '</button></div>'
      + '<p style="font-size:12px">' + esc(T.privacy) + ' <a href="/privacy.html#alerts">Privacy</a></p></form>';
    document.body.appendChild(modal);
    var f = modal.querySelector('form'), err = modal.querySelector('.xerr');
    function fail(m) { err.textContent = m; err.hidden = false; }
    modal.addEventListener('click', function (ev) {
      if (ev.target === modal || (ev.target.getAttribute && ev.target.getAttribute('data-x') === 'close')) close();
      if (ev.target.getAttribute && ev.target.getAttribute('data-x') === 'forgot') {
        var em = f.email.value.trim(); if (!em) return fail(T.need);
        call('/auth/v1/recover?redirect_to=' + encodeURIComponent(location.origin + '/alerts.html'), { method: 'POST', body: { email: em } }).then(function () { fail(T.sent); });
      }
    });
    document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && !modal.hidden) close(); });
    f.addEventListener('submit', function (ev) {
      ev.preventDefault(); err.hidden = true;
      var em = f.email.value.trim(), pw = f.password.value;
      if (!/^\S+@\S+\.\S+$/.test(em)) return fail(T.need);
      if (pw.length < 6) return fail(T.short);
      var btn = f.querySelector('[type=submit]'); btn.disabled = true;
      call('/auth/v1/signup', { method: 'POST', body: { email: em, password: pw } }).then(function (r) {
        if (r.ok && r.data && r.data.access_token) return r;
        if (r.ok && r.data && !r.data.access_token) return { confirm: true };
        return call('/auth/v1/token?grant_type=password', { method: 'POST', body: { email: em, password: pw } });
      }).then(function (r) {
        btn.disabled = false;
        if (r.confirm) return fail(T.confirm);
        if (!r.ok || !r.data || !r.data.access_token) return fail(r.status === 400 ? T.bad : T.err);
        var s = keep(r.data); s.e = s.e || em; setS(s); track('sign_up_alerts', '');
        close();
        load().then(function () { if (pending && !has(pending[0], pending[1])) toggle(pending[0], pending[1], pending[2]); pending = null; });
      }, function () { btn.disabled = false; fail(T.err); });
    });
    return modal;
  }
  function open() { box().hidden = false; setTimeout(function () { modal.querySelector('input').focus(); }, 30); }
  function close() { if (modal) modal.hidden = true; }

  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.xnotify, .xalert'); if (!b) return;
    ev.preventDefault(); ev.stopPropagation();
    var id = b.getAttribute('data-id'), region = b.getAttribute('data-rg') || rg(), price = b.getAttribute('data-price');
    if (!getS()) { pending = [id, region, price]; open(); return; }
    toggle(id, region, price).then(function (ok) { if (!ok) { pending = [id, region, price]; open(); } });
  }, true);

  function paint(b) {
    var on = has(b.getAttribute('data-id'), b.getAttribute('data-rg') || rg());
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    var s = b.querySelector('span:last-child'); if (s) s.textContent = on ? T.on : (b.classList.contains('xalert') ? (b.getAttribute('data-price') ? T.set : s.textContent) : T.notify);
  }
  function paintAll() { [].forEach.call(document.querySelectorAll('.xnotify, .xalert'), paint); }
  // A small "Notify me" beside the heart on every product card
  function decorate(root) {
    [].forEach.call((root || document).querySelectorAll('article.card'), function (c) {
      if (c.querySelector('.xnotify')) return;
      var a = c.querySelector('a[href^="/p/"]'), pic = c.querySelector('.pic'); if (!a || !pic) return;
      var id = a.getAttribute('href').replace(/^\/p\//, '').replace(/\.html$/, '');
      var b = document.createElement('button'); b.type = 'button'; b.className = 'xnotify xcard'; b.setAttribute('data-id', id);
      b.innerHTML = '<span aria-hidden="true">🔔</span> <span>' + esc(T.notify) + '</span>';
      pic.parentNode.insertBefore(b, pic.nextSibling); paint(b);
    });
  }
  // Translate the bell buttons on pages built in English
  [].forEach.call(document.querySelectorAll('.xnotify span:last-child'), function (s) { s.textContent = T.notify; });
  decorate();
  var g = document.getElementById('grid');
  if (g && window.MutationObserver) new MutationObserver(function () { decorate(g); }).observe(g, { childList: true, subtree: true });
  paintAll();
  if (getS()) load();

  // Nav link to "My alerts" when logged in
  if (getS()) { var nav = document.querySelector('header nav'); if (nav && !document.getElementById('xalertsnav')) { var l = document.createElement('a'); l.id = 'xalertsnav'; l.href = '/alerts.html'; l.innerHTML = '🔔<span class="xl">&nbsp;' + esc(T.mine) + '</span>'; nav.insertBefore(l, nav.querySelector('.langs')); } }

  // My alerts page: list, remove, log out, set a new password after a reset email
  var page = document.getElementById('xalerts');
  if (page) {
    var hash = new URLSearchParams(location.hash.slice(1));
    if (hash.get('type') === 'recovery' && hash.get('access_token')) {
      var at = hash.get('access_token');
      setS({ a: at, r: hash.get('refresh_token'), x: Date.now() + (+hash.get('expires_in') || 3600) * 1000 - 60000, e: '' });
      history.replaceState(null, '', location.pathname);
      var pf = document.getElementById('xnewpass'); pf.hidden = false;
      pf.addEventListener('submit', function (ev) {
        ev.preventDefault(); var pw = pf.querySelector('input').value; if (pw.length < 6) return toast(T.short);
        call('/auth/v1/user', { method: 'PUT', token: at, body: { password: pw } }).then(function (r) { toast(r.ok ? T.saved : T.err); if (r.ok) pf.hidden = true; });
      });
    }
    var who = document.getElementById('xwho'), list = document.getElementById('xlist'), none = document.getElementById('xnone'), out = document.getElementById('xlogout'), login = document.getElementById('xlogin');
    function render() {
      var s = getS();
      if (!s) { login.hidden = false; out.hidden = true; who.textContent = ''; list.innerHTML = ''; none.hidden = true; return; }
      login.hidden = true; out.hidden = false; who.textContent = s.e;
      token().then(function (t) {
        if (!t) return render();
        call('/rest/v1/price_alerts?select=product_id,region,price_at,created_at&order=created_at.desc', { token: t }).then(function (r) {
          var rows = (r.ok && r.data) || [];
          setMine(rows.map(function (a) { return a.product_id + '|' + a.region; }));
          none.hidden = rows.length > 0;
          fetch('/data/products.json').then(function (x) { return x.json(); }).then(function (d) {
            var by = {}; d.products.forEach(function (p) { by[p.id] = p; });
            list.innerHTML = rows.map(function (a) {
              var p = by[a.product_id]; var name = p ? p.brand + ' ' + p.name : a.product_id;
              return '<li><a href="/p/' + esc(a.product_id) + '.html">' + esc(name) + '</a> <small>' + esc(a.region) + (a.price_at != null ? ' · ' + esc(window.butyfyMoney ? window.butyfyMoney(a.price_at, a.region) : a.price_at) : '') + '</small>'
                + ' <button type="button" class="xalert" aria-pressed="true" data-id="' + esc(a.product_id) + '" data-rg="' + esc(a.region) + '"><span aria-hidden="true">🔔</span> <span>' + esc(T.on) + '</span></button></li>';
            }).join('');
          });
        });
      });
    }
    out.addEventListener('click', function () { token().then(function (t) { if (t) call('/auth/v1/logout', { method: 'POST', token: t }); setS(null); render(); }); });
    login.addEventListener('click', function () { pending = null; open(); });
    var _setS = setS; setS = function (s) { _setS(s); setTimeout(render, 0); };
    render();
  }
})();
