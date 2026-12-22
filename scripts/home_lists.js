// Splits dist/data/products.json into the small files the home page loads, by running the page's own script
// (src/index.html), so the product order rules are written only once. Called by build_site.py.
//   data/home-<region>.json  what the home page shows first, plus where the next rows of each section are
//   data/idx.json            search list: one value per product, in columns (name, brand, category...)
//   data/idx-<region>.json   the same products in that country: lowest and highest shown price, stores, flags
//   data/c/<n>.json          card details (photo, offers for all countries), CHUNK products per file
// A product's place in idx.json and in the c/ files is its "slot".
const fs = require('fs'), vm = require('vm'), crypto = require('crypto');
const html = fs.readFileSync('src/index.html', 'utf8');
const code = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
let page;
vm.runInNewContext(code, { window: { BUTYFY_BUILD: (x) => { page = x; } }, Intl, URLSearchParams, console });
if (!page) throw new Error('src/index.html did not hand over its functions');

const AHEAD = 150; // rows per home section that "See more" can show without the search list
const src = fs.readFileSync('dist/data/products.json', 'utf8');
const d = JSON.parse(src), P = d.products, regions = process.argv.slice(2);
const v = crypto.createHash('md5').update(src).update(code).digest('hex').slice(0, 10);
const save = (name, x) => { const t = JSON.stringify(x); fs.writeFileSync(`dist/data/${name}.json`, t); return t.length; };
const at = new Map(P.map((p, i) => [p, i]));

// Per country: rows of every product, and the first rows of each home section.
const R = {};
for (const rg of regions) {
  page.use(d, rg);
  const out = page.grid(true), h = { home: 1, v, rg, sample: d.sample, updated: d.updated, subs: d.subs, logos: d.logos, total: out.total, fc: out.fc, tb: {}, subn: {} };
  for (const c of Object.keys(page.CATS)) h.tb[c] = page.topBrands(c, 24);
  for (const c of Object.keys(d.subs || {})) { h.subn[c] = {}; for (const s of d.subs[c]) h.subn[c][s] = page.subCount(c, s); }
  const fb = out.fc.brand, names = Object.keys(fb).sort((a, b) => fb[b] - fb[a] || a.localeCompare(b));
  out.fc.nb = names.length; out.fc.brand = {}; for (const b of names.slice(0, 8)) out.fc.brand[b] = fb[b];
  const cols = { lo: [], hi: [], fl: [], real: [] };
  for (const r of page.rowsFor()) {
    const i = at.get(r.p);
    cols.lo[i] = r.low; cols.hi[i] = r.np > 1 ? r.high : 0; cols.real[i] = Object.keys(r.real);
    cols.fl[i] = (r.both ? 1 : 0) | (r.wm ? 2 : 0) | (r.pro ? 4 : 0) | (r.deal ? 8 : 0) | r.np << 4 | r.no << 7;
  }
  R[rg] = { h, cols, sections: out.sections.map((x) => ({ k: x.k, n: x.n, rows: x.rows.slice(0, AHEAD) })) };
}

// Slots: the first rows of the home sections together (so "See more" and a category need few files), then by brand
// (so a brand or a search does too).
const slot = new Map(), order = [];
const put = (p) => { if (!slot.has(p)) { slot.set(p, order.length); order.push(p); } };
for (const rg of regions) for (const s of R[rg].sections) s.rows.forEach((r) => put(r.p));
P.slice().sort((a, b) => (a.brand < b.brand ? -1 : a.brand > b.brand ? 1 : (a.rank || 1e6) - (b.rank || 1e6) || at.get(a) - at.get(b))).forEach(put);

const table = () => { const l = [], m = new Map(); return { l, i: (x) => { if (!m.has(x)) { m.set(x, l.length); l.push(x); } return m.get(x); } }; };
const brands = table(), cats = table(), subs = table(), C = Object.keys(page.COLS);
const idx = { v, sample: d.sample, subs: d.subs, logos: d.logos, n: [], b: [], c: [], s: [], k: [], r: [], z: [], o: [], x: {} };
order.forEach((p, i) => {
  idx.n.push(p.name); idx.b.push(brands.i(p.brand)); idx.c.push(cats.i(p.cat)); idx.s.push(p.sub ? subs.i(p.sub) + 1 : 0);
  idx.k.push((p.cols || []).reduce((a, c) => a | 1 << C.indexOf(c), 0)); idx.r.push(p.rank || 0); idx.z.push((p.size && p.size.v) || 0); idx.o.push(at.get(p));
  const x = {}; for (const f of ['top', 'sponsored', 'rating', 'reviews']) if (p[f]) x[f] = p[f];
  if (Object.keys(x).length) idx.x[i] = x;
});
Object.assign(idx, { brands: brands.l, cats: cats.l, sublist: subs.l });
const size = save('idx', idx);

for (const rg of regions) {
  const { h, cols, sections } = R[rg], stores = table(), sets = table(), out = { v, lo: [], hi: [], fl: [], st: [] };
  for (const p of order) {
    const i = at.get(p);
    out.lo.push(cols.lo[i] || 0); out.hi.push(cols.hi[i] || 0); out.fl.push(cols.fl[i] || 0);
    out.st.push(sets.i((cols.real[i] || []).map((s) => stores.i(s)).sort((a, b) => a - b).join()));
  }
  out.stores = stores.l; out.sets = sets.l.map((s) => (s ? s.split(',').map(Number) : []));
  const a = save('idx-' + rg, out);
  h.sections = sections.map((x) => ({ k: x.k, n: x.n, rows: x.rows.map((r, i) => {
    if (i >= page.PAGE) return { s: slot.get(r.p) };
    const p = {}; for (const f of ['id', 'cat', 'brand', 'name', 'image', 'size', 'sponsored', 'rating', 'reviews', 'dl']) if (r.p[f] != null) p[f] = r.p[f];
    return { p, rg, priced: r.priced, low: r.low, saving: r.saving, offers: r.offers.map((o) => ({ source: o.source, price: o.price, url: o.url })) };
  }) }));
  console.log(`Home file ${rg}: ${Math.round(save('home-' + rg, h) / 1024)} KB, search list ${Math.round(a / 1024)} + ${Math.round(size / 1024)} KB`);
}

// Card details, each file with its own small store table.
fs.mkdirSync('dist/data/c', { recursive: true });
const DROP = new Set(['image_large', 'image_credit', 'added', 'upc', 'ean', 'wait', 'o']);
for (let n = 0; n * page.CHUNK < order.length; n++) {
  const st = table();
  const p = order.slice(n * page.CHUNK, (n + 1) * page.CHUNK).map((p) => {
    const q = Object.fromEntries(Object.entries(p).filter(([k]) => !DROP.has(k)));
    q.o = Object.fromEntries(Object.entries(p.o || {}).map(([rg, l]) => [rg, l.map((x) => (typeof x === 'number' ? st.i(x) : Array.isArray(x) ? [st.i(x[0]), x[1]] : x))]));
    return q;
  });
  save('c/' + n, { v, stores: st.l.map((i) => d.stores[i]), p });
}
console.log(`Card files: ${Math.ceil(order.length / page.CHUNK)}`);
