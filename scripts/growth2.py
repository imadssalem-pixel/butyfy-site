"""US traffic pages, round 2 (Emad 2026-12-26: "you do all now and start building").

  /price-box.html             free price box for bloggers: pick a product, copy a snippet. The snippet holds a plain
                              link to the Butyfy product page (works without JavaScript) plus /embed/price-box.js,
                              which fills in today's prices.
  /embed/p/<id>.json          small per-product file for the box and the sale checker (US prices + price history summary)
  /embed/search-US.json       product list for the pickers: [id, brand, name]
  /is-this-sale-real.html     sale checker: today's lowest US price against the lowest/highest we've seen since tracking began
  /beauty-dupes-under-15.html famous products and the cheaper ones people compare them to (real prices, dupe <= $15)
  /beauty-sale-calendar.html  when the big US beauty sales usually happen, with links to the right pages

Called from build_extras.main(): build(x) gets that module (page, tile, grid, series, crumbs, PRODS, ...).
Only real US prices from the build (store_prices() skips flagged offers; eBay far below Walmart is already
removed by price_sanity.py). Dupes are worded "often compared to", never "same formula".
"""
import json, os, re, statistics
from datetime import date

import growth_pages as gp

RG = "US"
DUPE_MAX = 15.0

# (famous product words, dupe product words, short note on why people compare them). Words must all appear in brand + name.
DUPES = [
    ("charlotte tilbury flawless filter", "e.l.f. halo glow", "Both are glowy liquid bases you wear alone or mixed with foundation."),
    ("milk hydro grip primer", "e.l.f. power grip primer", "Both are sticky gel primers made to help makeup stay put."),
    ("too faced better than sex mascara", "essence lash princess", "Both are volumizing mascaras; Lash Princess is the famous budget pick."),
    ("laneige lip sleeping mask", "e.l.f. holy hydration lip mask", "Both are thick overnight lip masks."),
    ("dior lip glow oil", "nyx fat oil lip drip", "Both are glossy tinted lip oils."),
    ("rare beauty soft pinch", "e.l.f. camo liquid blush", "Both are very pigmented liquid blushes: one dot goes a long way."),
    ("benefit hoola", "e.l.f. putty bronzer", "Both are matte bronzers for warmth and contour."),
    ("fenty gloss bomb", "nyx butter gloss", "Both are shiny, non-sticky lip glosses."),
    ("nars radiant creamy concealer", "maybelline instant age rewind", "Both are creamy, medium-to-full coverage concealers."),
    ("urban decay all nighter setting spray", "nyx setting spray", "Both are setting sprays to help makeup last."),
    ("charlotte tilbury airbrush flawless setting spray", "e.l.f. stay all night", "Both are long-wear setting sprays."),
    ("tatcha dewy skin cream", "cerave moisturizing cream", "Both are rich creams for dry skin, at very different prices."),
    ("drunk elephant protini", "the inkey list peptide", "Both are peptide moisturizers."),
    ("glow recipe watermelon dew drops", "e.l.f. power grip dewy", "Both give a dewy, glowy finish."),
    ("supergoop unseen sunscreen", "e.l.f. suntouchable", "Both are clear, primer-like sunscreens."),
    ("summer fridays lip butter balm", "burt's bees lip", "Both are soft, everyday lip balms."),
    ("olaplex no. 3", "elizavecca", "Both are rinse-out treatments for damaged hair."),
    ("kerastase", "garnier fructis hair filler", "Both are repair treatments for damaged hair."),
]


def words_match(p, words):
    hay = (p["brand"] + " " + p["name"]).lower().replace("’", "'")
    return all(w in hay for w in words.lower().split())


def find(x, words):
    best = None
    for p in x.PRODS:
        if not words_match(p, words):
            continue
        sp = gp.store_prices(p, RG)
        if not sp:
            continue
        k = (p.get("rank") or 9999, -len(sp))
        if best is None or k < best[0]:
            best = (k, p, sp)
    return (best[1], best[2]) if best else (None, None)


def hist_summary(x, pid):
    pts = x.series(pid, RG)
    if not pts:
        return None
    # old wrong matches (other sizes, minis, suspect eBay listings) left odd points in the history: keep only
    # prices near the usual one, so the checker never calls a real price "high" against a $3.97 mini
    mid = statistics.median(v for _, v in pts)
    pts = [(d, v) for d, v in pts if mid * 0.6 <= v <= mid * 1.8]
    if not pts:
        return None
    vals = [v for _, v in pts]
    return {"since": pts[0][0], "low": round(min(vals), 2), "high": round(max(vals), 2),
            "typical": round(statistics.median(vals), 2), "n": len(pts)}


def build_embed_data(x):
    os.makedirs("dist/embed/p", exist_ok=True)
    rows, n = [], 0
    for p in sorted(x.PRODS, key=x.RANK):
        sp = gp.store_prices(p, RG)
        if not sp:
            continue
        top = sorted(sp.items(), key=lambda t: t[1])[:5]
        d = {"id": p["id"], "b": p["brand"], "n": x.bs.sizes(p["name"]), "img": p.get("image") or "",
             "u": f"{x.SITE}/p/{p['id']}.html", "pr": [[s, round(v, 2)] for s, v in top]}
        h = hist_summary(x, p["id"])
        if h:
            d["h"] = h
        with open(f"dist/embed/p/{p['id']}.json", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
        rows.append([p["id"], p["brand"], x.bs.sizes(p["name"])])
        n += 1
    with open("dist/embed/search-US.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    return n


PICKER_JS = r"""
<script>
(function(){
  var list=null, box=document.getElementById('q'), out=document.getElementById('hits');
  function load(cb){ if(list) return cb(); fetch('/embed/search-US.json').then(function(r){return r.json()}).then(function(j){list=j;cb()}); }
  function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  box.addEventListener('input', function(){
    var q=box.value.toLowerCase().trim(); if(q.length<2){out.innerHTML='';return}
    load(function(){
      var w=q.split(/\s+/), hits=[];
      for(var i=0;i<list.length && hits.length<12;i++){ var t=(list[i][1]+' '+list[i][2]).toLowerCase(); if(w.every(function(x){return t.indexOf(x)>=0})) hits.push(list[i]); }
      out.innerHTML=hits.map(function(h){return '<button type="button" class="hit" data-id="'+esc(h[0])+'"><b>'+esc(h[1])+'</b> '+esc(h[2])+'</button>'}).join('') || '<p class="sub">No match yet. Try fewer words, like the brand and one word of the name.</p>';
    });
  });
  out.addEventListener('click', function(ev){ var b=ev.target.closest('.hit'); if(b){ out.innerHTML=''; box.value=b.textContent; window.pick(b.getAttribute('data-id')); } });
})();
</script>
<style>.hit{display:block;width:100%;text-align:left;padding:10px 12px;border:1px solid #eee;background:#fff;border-radius:10px;margin:6px 0;cursor:pointer;font:inherit}
.hit:hover{border-color:#E8669B}#q{width:100%;padding:14px;border:2px solid #E8669B;border-radius:12px;font:inherit;font-size:17px}</style>
"""

BOX_JS = r"""/* Butyfy price box: https://butyfy.com/price-box.html (free to use). Fills <div class="butyfy-box" data-id="..."> with today's US prices. */
(function(){
  var css='.butyfy-box{font-family:system-ui,-apple-system,Segoe UI,Arial,sans-serif;border:1px solid #f0d5e0;border-radius:14px;padding:14px 16px;max-width:420px;background:#fff;color:#222;line-height:1.35}'
   +'.butyfy-box .bb-h{display:flex;gap:10px;align-items:center;margin-bottom:8px}.butyfy-box img{width:52px;height:52px;object-fit:contain;border-radius:8px;background:#faf6f8}'
   +'.butyfy-box .bb-b{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:#A81F5A;font-weight:700}.butyfy-box .bb-n{font-size:15px;font-weight:600}'
   +'.butyfy-box .bb-r{display:flex;justify-content:space-between;padding:6px 0;border-top:1px solid #f5eef1;font-size:15px}.butyfy-box .bb-r.lo b{color:#0B7A3E}'
   +'.butyfy-box .bb-f{display:flex;justify-content:space-between;align-items:center;margin-top:8px;font-size:12px;color:#777}'
   +'.butyfy-box a.bb-go{background:#E8669B;color:#fff!important;text-decoration:none;padding:7px 12px;border-radius:999px;font-weight:700;font-size:13px}';
  var st=document.createElement('style'); st.textContent=css; document.head.appendChild(st);
  function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function money(v){return '$'+Number(v).toFixed(2)}
  var boxes=document.querySelectorAll('.butyfy-box[data-id]');
  Array.prototype.forEach.call(boxes,function(el){
    var id=el.getAttribute('data-id'); if(!/^[a-z0-9-]+$/.test(id)) return;
    fetch('https://butyfy.com/embed/p/'+id+'.json').then(function(r){return r.json()}).then(function(d){
      var rows=d.pr.slice(0,3).map(function(p,i){return '<div class="bb-r'+(i?'':' lo')+'"><span>'+esc(p[0])+'</span><b>'+money(p[1])+'</b></div>'}).join('');
      el.innerHTML='<div class="bb-h">'+(d.img?'<img src="'+esc(d.img)+'" alt="">':'')+'<div><div class="bb-b">'+esc(d.b)+'</div><div class="bb-n">'+esc(d.n)+'</div></div></div>'
        +rows+'<div class="bb-f"><span>US prices today, by Butyfy</span><a class="bb-go" href="'+esc(d.u)+'" target="_blank" rel="noopener">Compare all prices</a></div>';
    }).catch(function(){});
  });
})();
"""


def build_price_box(x):
    os.makedirs("dist/embed", exist_ok=True)
    with open("dist/embed/price-box.js", "w", encoding="utf-8") as f:
        f.write(BOX_JS)
    body = ('<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Free price box for beauty bloggers</h1>'
            '<p class="sub">Writing about a beauty product? Add a small box that shows its price today at different US stores. '
            'It updates by itself every day, it&rsquo;s free, and there&rsquo;s no sign-up.</p>'
            '<h2 class="display" style="font-size:22px;margin-top:24px">1. Find the product</h2>'
            '<input id="q" type="search" placeholder="Brand and product, e.g. CeraVe moisturizing cream" autocomplete="off"><div id="hits"></div>'
            '<div id="step2" style="display:none"><h2 class="display" style="font-size:22px;margin-top:24px">2. Preview</h2><div id="prev"></div>'
            '<h2 class="display" style="font-size:22px;margin-top:24px">3. Copy this code into your post (HTML view)</h2>'
            '<textarea id="code" readonly style="width:100%;height:120px;font-family:monospace;font-size:13px;padding:10px;border-radius:10px;border:1px solid #ddd"></textarea>'
            '<p><button type="button" id="copy" style="background:#E8669B;color:#fff;border:0;border-radius:999px;padding:10px 18px;font-weight:700;cursor:pointer">Copy code</button></p></div>'
            '<h2 class="display" style="font-size:22px;margin-top:28px">Good to know</h2>'
            '<ul class="sub" style="font-size:15px"><li>Prices are US prices from our daily check of stores like Walmart, Target, Ulta and eBay. They can change during the day.</li>'
            '<li>The box shows the 3 lowest prices and a link to compare all of them on Butyfy.</li>'
            '<li>Works on WordPress, Blogger, Squarespace, Wix and any site that accepts HTML. If scripts are blocked, a plain link still shows.</li>'
            '<li>Questions? <a href="/contact.html">Contact us</a>.</li></ul>'
            + PICKER_JS +
            """<script>
window.pick=function(id){
  var code='<div class="butyfy-box" data-id="'+id+'"><a href="https://butyfy.com/p/'+id+'.html">Compare prices on Butyfy</a></div>\\n<script src="https://butyfy.com/embed/price-box.js" async><\\/script>';
  document.getElementById('code').value=code;
  document.getElementById('prev').innerHTML='<div class="butyfy-box" data-id="'+id+'"><a href="/p/'+id+'.html">Compare prices on Butyfy</a></div>';
  document.getElementById('step2').style.display='block';
  var s=document.createElement('script'); s.src='/embed/price-box.js?'+Date.now(); document.body.appendChild(s);
};
document.getElementById('copy').onclick=function(){var t=document.getElementById('code');t.select();try{navigator.clipboard.writeText(t.value)}catch(e){document.execCommand('copy')}this.textContent='Copied!'};
</script>""")
    x.page("/price-box.html", "Free beauty price box for bloggers: today's US prices in your post | Butyfy",
           "Add a free, self-updating price box to your beauty blog post: today's prices at Walmart, Target, Ulta, eBay and more. No sign-up.",
           body, ld=[x.crumbs("Price box for bloggers", "/price-box.html")])


def build_sale_checker(x):
    body = ('<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Is this beauty sale real?</h1>'
            '<p class="sub">Type a product. We compare today&rsquo;s lowest US price with every price we&rsquo;ve recorded for it, '
            'so you can see if a &ldquo;sale&rdquo; is really cheaper than usual.</p>'
            '<input id="q" type="search" placeholder="Brand and product, e.g. Olaplex No. 3" autocomplete="off"><div id="hits"></div><div id="res"></div>'
            '<h2 class="display" style="font-size:22px;margin-top:28px">How it works</h2>'
            '<ul class="sub" style="font-size:15px"><li>Every day we record the lowest price for each product across the US stores we check.</li>'
            '<li>We started recording in December 2026, so for now the history is short. The result always says how far back it goes.</li>'
            '<li>&ldquo;Lowest we&rsquo;ve seen&rdquo; means lowest since that date, not lowest ever.</li>'
            '<li>See today&rsquo;s biggest real drops on <a href="/price-drops.html">price drops</a>, and when stores usually run sales on the <a href="/beauty-sale-calendar.html">beauty sale calendar</a>.</li></ul>'
            + PICKER_JS +
            r"""<script>
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function m(v){return '$'+Number(v).toFixed(2)}
window.pick=function(id){
  fetch('/embed/p/'+id+'.json').then(function(r){return r.json()}).then(function(d){
    var now=d.pr[0][1], h=d.h, v, c;
    if(!h || h.n<3){ v='Too new to judge'; c='#777'; }
    else if(h.high-h.low<0.01){ v='Normal price: it hasn&rsquo;t changed since '+esc(h.since); c='#A0782B'; }
    else if(now<=h.low*1.01){ v='Yes: lowest price we&rsquo;ve seen since '+esc(h.since); c='#0B7A3E'; }
    else if(now<h.typical*0.97){ v='Good: below its usual price'; c='#34B864'; }
    else if(now<=h.typical*1.03){ v='Normal price: not a special deal right now'; c='#A0782B'; }
    else { v='No: higher than usual right now'; c='#A81F5A'; }
    var rows=d.pr.map(function(p){return '<tr><td>'+esc(p[0])+'</td><td><b>'+m(p[1])+'</b></td></tr>'}).join('');
    document.getElementById('res').innerHTML='<div style="border:1px solid #f0d5e0;border-radius:14px;padding:16px;margin-top:16px">'
      +'<div style="font-size:13px;text-transform:uppercase;color:#A81F5A;font-weight:700">'+esc(d.b)+'</div><div style="font-size:18px;font-weight:600">'+esc(d.n)+'</div>'
      +'<p style="font-size:20px;font-weight:700;color:'+c+';margin:12px 0">'+v+'</p>'
      +'<p class="sub" style="margin:0 0 8px">Lowest today: <b>'+m(now)+'</b> at '+esc(d.pr[0][0])
      +(h?' · Lowest seen: '+m(h.low)+' · Highest seen: '+m(h.high)+' · Usual: '+m(h.typical)+' (since '+esc(h.since)+')':'')+'</p>'
      +'<table style="width:100%;font-size:15px">'+rows+'</table>'
      +'<p style="margin-top:12px"><a href="/p/'+esc(d.id)+'.html">See the price chart and every store &rarr;</a></p></div>';
  });
};
</script>""")
    x.page("/is-this-sale-real.html", "Is this beauty sale real? Free price history checker | Butyfy",
           "Check if a beauty sale is a real deal: compare today's lowest US price with the price history we've recorded for the product.",
           body, ld=[x.crumbs("Is this sale real?", "/is-this-sale-real.html")])


def build_dupes(x):
    e = x.e
    cards = []
    for fw, dw, note in DUPES:
        fp, fsp = find(x, fw)
        dp, dsp = find(x, dw)
        if not fp or not dp or fp["id"] == dp["id"]:
            continue
        flo, dlo = min(fsp.values()), min(dsp.values())
        if dlo > DUPE_MAX or dlo >= flo or flo < gp.MIN_PRICE or dlo < gp.MIN_PRICE:
            continue
        cards.append((flo - dlo, fp, dp, flo, dlo, note, min(fsp, key=fsp.get), min(dsp, key=dsp.get)))
    cards.sort(key=lambda c: -c[0])
    if len(cards) < 4:
        print(f"Dupes page skipped: only {len(cards)} pairs with real prices")
        return 0
    items = "".join(
        f'<section style="border:1px solid #f0d5e0;border-radius:16px;padding:16px;margin:16px 0">'
        f'<h2 class="display" style="font-size:20px;margin:0 0 6px">{e(fp["brand"])} {e(x.bs.sizes(fp["name"]))} vs {e(dp["brand"])} {e(x.bs.sizes(dp["name"]))}</h2>'
        f'<p class="sub" style="margin:0 0 10px">{e(note)} The dupe is <b>{gp.usd(save)} less</b> today.</p>'
        + x.grid([x.tile(fp, '<span class="xbrand">The famous one</span>', only="US"),
                  x.tile(dp, '<span class="xbrand" style="color:#0a7d3c">The dupe' + (' (eBay: check the seller rating)' if dst == "eBay" else "") + '</span>', only="US")])
        + '</section>'
        for save, fp, dp, flo, dlo, note, fst, dst in cards)
    yr = date.today().year + (1 if date.today().month == 12 else 0)
    x.page("/beauty-dupes-under-15.html", f"Best beauty dupes under $15 ({yr}): famous products vs cheaper picks | Butyfy",
           "Popular beauty dupes under $15 next to the famous products they're compared to, with today's lowest US price for both.",
           '<h1 class="display" style="font-size:clamp(28px,4vw,44px)">Beauty dupes under $15</h1>'
           '<p class="sub">Famous makeup, skincare and hair products next to the cheaper products people often compare them to. '
           'A dupe is a similar type of product, not the same formula, so the feel and results can differ. '
           'Prices are the lowest US prices we found today and update daily.</p>' + items
           + '<p class="sub" style="margin-top:20px">Want to know if a sale is real? Try the <a href="/is-this-sale-real.html">sale checker</a>. '
             'For more, see <a href="/viral-beauty-products.html">viral beauty products</a> and <a href="/price-drops.html">today&rsquo;s price drops</a>.</p>',
           ld=[x.crumbs("Beauty dupes under $15", "/beauty-dupes-under-15.html")], wide=True)
    return len(cards)


CAL = [
    ("January", "After-holiday and January sales", "Stores clear holiday sets and stock. Ulta usually runs its Love Your Skin event (daily skincare deals) in January.", "/january-sales-beauty-deals.html", "January beauty deals"),
    ("February", "Valentine&rsquo;s Day", "Perfume, lipstick and gift sets go on promotion in the first two weeks of February.", "/valentines-day-beauty-gifts.html", "Valentine&rsquo;s Day beauty gifts"),
    ("March", "Ulta 21 Days of Beauty and Amazon Big Spring Sale", "Ulta&rsquo;s biggest sale usually starts in March: a few brands each day at up to 50% off. Amazon&rsquo;s spring sale is often in March too.", "/price-drops.html", "today&rsquo;s price drops"),
    ("April", "Sephora Spring Savings Event", "Sephora usually holds its spring sale for members in April (higher discounts for higher tiers).", "/price-drops.html", "today&rsquo;s price drops"),
    ("May", "Memorial Day sales", "Many stores run sitewide deals on Memorial Day weekend (the last Monday in May).", "/gifts-under-25.html", "beauty gifts under $25"),
    ("July", "Amazon Prime Day and July 4th", "Prime Day is usually in July and includes many beauty brands. Other stores run rival sales the same week.", "/price-drops.html", "today&rsquo;s price drops"),
    ("August", "Back to school", "Drugstore skincare, deodorant and hair care often go on promotion.", "/guide-drugstore-moisturizers.html", "best drugstore moisturizers"),
    ("September", "Ulta Fall Haul", "Ulta often runs a fall sale with daily deals in September.", "/price-drops.html", "today&rsquo;s price drops"),
    ("October", "Amazon fall Prime event", "Amazon has held a second Prime sale in October in recent years.", "/price-drops.html", "today&rsquo;s price drops"),
    ("November", "Black Friday and Cyber Monday", "The biggest beauty discounts of the year, plus Sephora&rsquo;s fall Savings Event in early November.", "/gifts-under-25.html", "beauty gifts under $25"),
    ("December", "Holiday gift sets", "Value sets are everywhere. After Christmas, leftover sets are marked down.", "/gifts-under-25.html", "beauty gifts under $25"),
]


def build_calendar(x):
    yr = date.today().year + (1 if date.today().month == 12 else 0)
    rows = "".join(f'<tr><td style="white-space:nowrap;vertical-align:top;padding:10px 12px 10px 0"><b>{m}</b></td>'
                   f'<td style="padding:10px 0"><b>{t}</b><br><span class="sub" style="font-size:15px">{d} See <a href="{u}">{lt}</a>.</span></td></tr>'
                   for m, t, d, u, lt in CAL)
    x.page("/beauty-sale-calendar.html", f"US beauty sale calendar {yr}: when Ulta, Sephora and Amazon have sales | Butyfy",
           f"When the big US beauty sales usually happen in {yr}: Ulta 21 Days of Beauty, Sephora Savings Event, Prime Day, Black Friday and more.",
           f'<h1 class="display" style="font-size:clamp(28px,4vw,44px)">US beauty sale calendar {yr}</h1>'
           '<p class="sub">When the big beauty sales usually happen, month by month. Stores announce exact dates only a few weeks ahead, '
           'so treat these as &ldquo;usually&rdquo;, not promises. Outside sale season, comparing stores often saves just as much: '
           'the same product can cost 20&ndash;30% more at one store than another on the same day (see our <a href="/beauty-price-index.html">Beauty Price Index</a>).</p>'
           f'<table style="width:100%;border-collapse:collapse;margin-top:12px">{rows}</table>'
           '<p class="sub" style="margin-top:20px">Before you buy in a sale, check it with the <a href="/is-this-sale-real.html">sale checker</a>.</p>',
           ld=[x.crumbs("Beauty sale calendar", "/beauty-sale-calendar.html")])


def build(x):
    n = build_embed_data(x)
    build_price_box(x)
    build_sale_checker(x)
    nd = build_dupes(x)
    build_calendar(x)
    print(f"Traffic pages 2: price box + sale checker data for {n} US products, {nd} dupe pairs, sale calendar")
