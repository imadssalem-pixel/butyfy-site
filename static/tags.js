// First script on every page (scripts/build_site.py fills in the {{...}} IDs). Loads Analytics, Tag Manager, AdSense and
// Skimlinks, and holds them back in the UK and Europe until the visitor agrees (Emad 2026-12-28). Europe is judged by the
// device time zone, no IP lookup; everywhere else every tag runs straight away. Any new tag that can set cookies must go
// through butyfyTag('stats' | 'ads' | 'both', fn). The banner is choices.js, which only European visitors download.
// Preview the banner from anywhere: butyfy.com/?cookies=preview
// Choice in localStorage "butyfy-cookies": {stats: 0|1, ads: 0|1, t: time}. Asked again after 180 days.
window.dataLayer = window.dataLayer || [];
function gtag() { dataLayer.push(arguments); }
(function (w, d) {
  var KEY = 'butyfy-cookies', z = '', c = null, q = [];
  try { z = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
  // The address as opened: the home page tidies its own URL before this runs.
  var opened = location.href; try { opened = performance.getEntriesByType('navigation')[0].name; } catch (e) {}
  // Europe by time zone, plus EU islands and territories outside the Europe/ zones. No usable zone: go by browser language.
  var eu = /^Europe\/|^Atlantic\/(Canary|Madeira|Azores|Reykjavik|Faroe|Faeroe|Jan_Mayen)$|^Arctic\/|^Africa\/Ceuta$|^Asia\/(Nicosia|Famagusta)$|^America\/(Cayenne|Guadeloupe|Martinique|Marigot|St_Barthelemy)$|^Indian\/(Reunion|Mayotte)$/.test(z)
    || (/^$|^UTC$|^Etc\//.test(z) && /-(GB|IE|DE|FR|ES|IT|NL|BE|AT|PT|SE|DK|FI|NO|IS|LI|CH|PL|CZ|SK|HU|RO|BG|GR|HR|SI|EE|LV|LT|LU|MT|CY)$/i.test(navigator.language || ''))
    || /[?&]cookies=preview\b/.test(opened);
  try { c = JSON.parse(localStorage.getItem(KEY)); if (!c || !(Date.now() - c.t < 15552e6)) c = null; } catch (e) { c = null; }
  function ok(k) { return !eu || !!c && (k === 'both' ? !!(c.stats && c.ads) : !!c[k]); }
  function js(u, late, first) {
    function go() { if (first) first(); var s = d.createElement('script'); s.async = true; if (/adsbygoogle/.test(u)) s.crossOrigin = 'anonymous'; s.src = u; d.head.appendChild(s); }
    if (late && d.readyState !== 'complete') w.addEventListener('load', go); else go();
  }
  function signal(cmd) {
    var a = c.ads ? 'granted' : 'denied';
    gtag('consent', cmd, { analytics_storage: c.stats ? 'granted' : 'denied', ad_storage: a, ad_user_data: a, ad_personalization: a });
  }
  if (eu && c) signal('default');
  w.butyfyTag = function (k, f) { if (ok(k)) f(js); else q.push([k, f]); };
  w.butyfyConsent = { eu: eu, ok: ok, get: function () { return c; }, set: function (stats, ads) {
    // 'default' must come before the first Google tag; later changes are updates.
    var cmd = c ? 'update' : 'default';
    c = { stats: stats ? 1 : 0, ads: ads ? 1 : 0, t: Date.now() };
    try { localStorage.setItem(KEY, JSON.stringify(c)); } catch (e) {}
    signal(cmd);
    q = q.filter(function (x) { if (ok(x[0])) { x[1](js); return false; } return true; });
  } };
  if (eu && w.top === w) js('{{CHOICES}}');
})(window, document);
butyfyTag('both', function (js) { // Tag Manager, for extra tags only: Analytics must not be added there too
  if ('{{GTM}}') js('https://www.googletagmanager.com/gtm.js?id={{GTM}}', 1, function () { dataLayer.push({ 'gtm.start': Date.now(), event: 'gtm.js' }); });
});
butyfyTag('stats', function (js) {
  if (!'{{GA}}') return;
  gtag('js', new Date()); gtag('config', '{{GA}}');
  js('https://www.googletagmanager.com/gtag/js?id={{GA}}', 1); // after the page, so it never slows the first view
});
butyfyTag('ads', function (js) {
  if ('{{ADSENSE}}') js('https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={{ADSENSE}}');
  if ('{{SKIM}}' && document.querySelector('[data-skim]')) js('{{SKIM}}'); // turns store links into affiliate links
});
