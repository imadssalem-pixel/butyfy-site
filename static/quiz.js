/* Hair and body routine quizzes: picks from /data/routine-<kind>.json (built by scripts/quizzes.py).
   Words and scoring settings come from the page (#quiz-cfg), so one file serves every language. */
(function () {
  var cfgEl = document.getElementById('quiz-cfg'), form = document.getElementById('quiz'), out = document.getElementById('routine');
  if (!cfgEl || !form || !out) return;
  var C = JSON.parse(cfgEl.textContent), U = C.ui, data = null;
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function hits(p, list) { return (list || []).filter(function (t) { return p.t.indexOf(t) !== -1; }); }
  fetch('/data/routine-' + C.kind + '.json').then(function (r) { return r.json(); }).then(function (d) { data = d; });
  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    if (!data) { out.textContent = U.loading; return; }
    var f = new FormData(form), type = f.get('type'), goal = f.get('goal'), budget = +f.get('budget'), RG = window.butyfyRegion || 'US', money = window.butyfyMoney;
    var html = '', total = 0, counted = 0, used = {};
    var goalTags = C.goal[goal] || [], typeTags = C.type[type] || [], avoid = C.avoid[type] || [];
    C.steps.forEach(function (st) {
      var key = st[0], items = data[key] || [], w = C.weight[key] || 2, scored = [], feat = null;
      items.forEach(function (p) {
        var pr = p.pr[RG];
        if (budget && pr && pr[0] > budget) return;
        var g = hits(p, goalTags), t = hits(p, typeTags), why = [];
        g.concat(t).forEach(function (x) { if (why.length < 2 && C.why[x] && why.indexOf(C.why[x]) === -1) why.push(C.why[x]); });
        if (p.f) { if (!feat && !used[p.id]) feat = [0, p, why, pr]; return; }  // Celixi: shown between two competitors
        var s = (1 - Math.min(p.r, 9999) / 9999) * 1.5;
        if (!pr) s -= 1.5;
        s += w * Math.min(g.length, 2) + 1.5 * Math.min(t.length, 2) - 1.5 * hits(p, avoid).length;
        if (!g.length) s -= 0.5;
        scored.push([s, p, why, pr]);
      });
      scored.sort(function (a, b) { return b[0] - a[0]; });
      var picks = [], brands = {}, want = feat ? 2 : 3;
      for (var i = 0; i < scored.length && picks.length < want; i++) {
        var b = scored[i][1].b.toLowerCase().split(/[\s-]/)[0];
        if (brands[b] || used[scored[i][1].id]) continue;
        brands[b] = 1; picks.push(scored[i]);
      }
      if (feat && picks.length) picks.splice(1, 0, feat);
      if (!picks.length) return;
      if (picks[0][3]) { total += picks[0][3][0]; counted++; }
      html += '<section class="xstep"><h2 class="display">' + esc(st[1]) + '</h2><div class="xgrid">' + picks.map(function (x, k) {
        var p = x[1], pr = x[3]; used[p.id] = 1;
        return '<a class="xtile" href="/p/' + esc(p.id) + '.html"><span class="xpic">' + (p.img ? '<img src="' + esc(p.img) + '" alt="" loading="lazy">' : '<span class="ini">' + esc(p.b.charAt(0)) + '</span>') + '</span>'
          + (p.f ? '<span class="flag info">' + esc(U.feat) + '</span>' : k === 0 ? '<span class="flag">' + esc(U.top) + '</span>' : '<span class="xbrand">' + esc(U.alt) + '</span>')
          + '<span class="xbrand">' + esc(p.b) + '</span><span class="xname">' + esc(p.n) + '</span>'
          + (x[2].length ? '<span class="xbrand">' + esc(U.why + x[2].join(' · ')) + '</span>' : '')
          + '<span class="bp">' + (pr ? '<strong>' + esc(money(pr[0])) + '</strong> ' + esc(U.at) + ' ' + esc(pr[1]) : '<span style="color:var(--muted)">' + esc(U.see) + '</span>') + '</span>'
          + '<button type="button" class="xheart" data-id="' + esc(p.id) + '" data-save="' + esc(U.save) + '" data-saved="' + esc(U.saved) + '">♡ <span>' + esc(U.save) + '</span></button></a>';
      }).join('') + '</div></section>';
    });
    if (counted) html += '<p class="xtotal">' + esc(U.total + money(total)) + (counted < C.steps.length ? esc(U.partial.replace('{n}', counted)) : '') + '</p>';
    out.innerHTML = html || '<p class="sub">' + esc(U.none) + '</p>';
    if (window.butyfyDecorate) window.butyfyDecorate(out);
    out.scrollIntoView({ behavior: 'smooth', block: 'start' });
    try { if (window.gtag) gtag('event', 'routine_quiz_' + C.kind, { quiz_type: type, goal: goal, budget: budget }); } catch (e) {}
  });
})();
