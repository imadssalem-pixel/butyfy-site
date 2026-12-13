/* "Find my routine" quiz: picks from /data/routine.json (built by scripts/build_extras.py). */
(function () {
  var GOAL = { acne: ['salicylic acid', 'benzoyl peroxide', 'niacinamide', 'azelaic acid', 'zinc pca', 'mandelic acid'],
    spots: ['vitamin c', 'niacinamide', 'tranexamic acid', 'alpha arbutin', 'azelaic acid'],
    lines: ['retinol', 'retinal', 'retinyl', 'peptides', 'bakuchiol'],
    redness: ['centella', 'panthenol', 'azelaic acid', 'ceramides'],
    dull: ['vitamin c', 'glycolic acid', 'niacinamide', 'mandelic acid'],
    hydrate: ['hyaluronic acid', 'ceramides', 'squalane', 'panthenol'] };
  var TYPE = { dry: ['dry skin'], oily: ['oily and acne-prone skin'], combo: ['oily and acne-prone skin', 'dry skin'], normal: [], sensitive: ['sensitive skin'] };
  var data = null, form = document.getElementById('quiz'), out = document.getElementById('routine');
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  fetch('/data/routine.json').then(function (r) { return r.json(); }).then(function (d) { data = d; });
  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    if (!data) { out.textContent = 'Loading products, try again in a second.'; return; }
    var f = new FormData(form), type = f.get('type'), goal = f.get('goal'), budget = +f.get('budget'), RG = window.butyfyRegion || 'US', money = window.butyfyMoney;
    var html = '', total = 0, counted = 0, used = {};
    Object.keys(data).forEach(function (step) {
      var S = data[step], scored = [];
      S.items.forEach(function (p) {
        var pr = p.pr[RG], why = [], s = (1 - Math.min(p.r, 9999) / 9999) * 1.5;
        if (budget && pr && pr[0] > budget) return;
        if (!pr) s -= 1.5;
        var g = GOAL[goal].filter(function (a) { return p.a.indexOf(a) !== -1; });
        if (g.length) { s += (step === 'serum' ? 3 : 1.2) * Math.min(g.length, 2); why.push('has ' + g.slice(0, 2).join(' and ')); }
        else if (step === 'serum') s -= 1;
        var t = TYPE[type].filter(function (x) { return p.s.indexOf(x) !== -1; });
        if (t.length) { s += 2; why.push('may suit ' + t[0]); }
        if (p.f) { s += type === 'sensitive' ? 3 : 0.3; if (type === 'sensitive') why.push('fragrance-free'); }
        else if (type === 'sensitive' && p.k) s -= 3;
        if (type === 'sensitive' && (p.a.indexOf('retinol') !== -1 || p.a.indexOf('glycolic acid') !== -1)) s -= 2;
        scored.push([s, p, why, pr]);
      });
      scored.sort(function (a, b) { return b[0] - a[0]; });
      var picks = [], brands = {};
      for (var i = 0; i < scored.length && picks.length < 3; i++) { var b = scored[i][1].b.toLowerCase(); if (brands[b] || used[scored[i][1].id]) continue; brands[b] = 1; picks.push(scored[i]); }
      if (!picks.length) return;
      if (picks[0][3]) { total += picks[0][3][0]; counted++; }
      html += '<section class="xstep"><h2 class="display">' + esc(S.label) + '</h2><div class="xgrid">' + picks.map(function (x, k) {
        var p = x[1], pr = x[3]; used[p.id] = 1;
        return '<a class="xtile" href="/p/' + esc(p.id) + '.html"><span class="xpic">' + (p.img ? '<img src="' + esc(p.img) + '" alt="" loading="lazy">' : '<span class="ini">' + esc(p.b.charAt(0)) + '</span>') + '</span>'
          + (k === 0 ? '<span class="flag">Top pick</span>' : '<span class="xbrand">Alternative</span>')
          + '<span class="xbrand">' + esc(p.b) + '</span><span class="xname">' + esc(p.n) + '</span>'
          + (x[2].length ? '<span class="xbrand">Why: ' + esc(x[2].join(' · ')) + '</span>' : '')
          + '<span class="bp">' + (pr ? '<strong>' + esc(money(pr[0])) + '</strong> at ' + esc(pr[1]) : '<span style="color:var(--muted)">See prices</span>') + '</span>'
          + '<button type="button" class="xheart" data-id="' + esc(p.id) + '">♡ <span>Save</span></button></a>';
      }).join('') + '</div></section>';
    });
    if (counted) html += '<p class="xtotal">Top picks total: ' + esc(money(total)) + (counted < 4 ? ' (for the ' + counted + ' with a price today)' : '') + '</p>';
    out.innerHTML = html || '<p class="sub">No matches with this budget yet. Try a higher budget.</p>';
    if (window.butyfyDecorate) window.butyfyDecorate(out);
    out.scrollIntoView({ behavior: 'smooth', block: 'start' });
    try { if (window.gtag) gtag('event', 'routine_quiz', { skin_type: type, goal: goal, budget: budget }); } catch (e) {}
  });
})();
