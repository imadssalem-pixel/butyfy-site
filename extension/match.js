// Finds the Butyfy product that is the same as the one on a store page.
// Same rules as scripts/match.py on the site: most of the product name's words must be in the
// page title, and the size must be the same when both have one (a travel size or value pack is a
// different product). A barcode (UPC/EAN) match wins over everything.

const STOP = new Set(["the", "and", "for", "with", "of", "a", "an", "to", "in", "by", "new", "pack",
  "oz", "fl", "ml", "g", "ct", "count", "size", "travel", "full", "free", "shipping", "brand"]);
const SIZE = /(\d+(?:[.,]\d+)?)\s*(fl\.?\s*oz|oz|ml|g|gr|l|ct|count)\b/gi;

export function norm(s) {
  return (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/['’]/g, "");
}
export function tokens(s) {
  return norm(s).match(/[a-z0-9]+/g) || [];
}
function words(s, skip) {
  return tokens(s).filter((w) => !STOP.has(w) && !/^\d+$/.test(w) && !(skip && skip.has(w)));
}
export function sizes(s) {
  const out = new Set();
  for (const m of (s || "").matchAll(SIZE)) {
    const v = parseFloat(m[1].replace(",", "."));
    const u = m[2].toLowerCase().replace(/[\s.]/g, "");
    if (u === "floz" || u === "oz") {
      out.add("oz" + Math.round(v * 10) / 10); out.add("ml" + Math.round((v * 29.57) / 5) * 5);
    } else if (u === "ml") {
      out.add("ml" + Math.round(v / 5) * 5); out.add("oz" + Math.round((v / 29.57) * 10) / 10);
    } else if (u === "l") {
      out.add("ml" + Math.round((v * 1000) / 5) * 5);
    } else {
      out.add((u === "gr" ? "g" : u === "count" ? "ct" : u) + v);
    }
  }
  return out;
}
function has(set, w) {
  return set.has(w) || (w.length > 4 && set.has(w.slice(0, -1))) || set.has(w + "s");
}
const digits = (g) => String(g || "").replace(/\D/g, "").replace(/^0+/, "");

// index = {brands: [...], items: [[id, brandIdx, name, upc, regions]], brandKey: Map, byBrand: Map}
export function prepare(doc) {
  const brandKey = new Map();
  const byBrand = new Map();
  doc.b.forEach((b, i) => {
    const k = tokens(b).join(" ");
    if (k && !brandKey.has(k)) brandKey.set(k, i);
    const k2 = k.replace(/ /g, "");
    if (k2 && !brandKey.has(k2)) brandKey.set(k2, i);
  });
  const byUpc = new Map();
  doc.p.forEach((p, n) => {
    if (!byBrand.has(p[1])) byBrand.set(p[1], []);
    byBrand.get(p[1]).push(n);
    const u = digits(p[3]);
    if (u) byUpc.set(u, n);
  });
  // Longest brand names first, so "La Roche-Posay" wins over "La" style partial hits.
  const brandList = [...brandKey.entries()].filter(([k]) => k.length >= 3).sort((a, b) => b[0].length - a[0].length);
  return { doc, brandKey, byBrand, byUpc, brandList };
}

function findBrands(ix, brand, title) {
  const out = [];
  const bk = tokens(brand).join(" ");
  if (bk) {
    const i = ix.brandKey.get(bk) ?? ix.brandKey.get(bk.replace(/ /g, ""));
    if (i !== undefined) out.push(i);
  }
  const t = " " + tokens(title).join(" ") + " ";
  for (const [k, i] of ix.brandList) {
    if (out.length >= 3) break;
    if (!out.includes(i) && (t.includes(" " + k + " ") || (k.length >= 6 && !k.includes(" ") && t.replace(/ /g, "").startsWith(k)))) out.push(i);
  }
  return out;
}

// page = {title, brand, gtin}; returns {n, score} or null.
export function findMatch(ix, page) {
  const g = digits(page.gtin);
  if (g && ix.byUpc.has(g)) return { n: ix.byUpc.get(g), score: 1, by: "barcode" };
  const title = [page.brand, page.title].filter(Boolean).join(" ");
  const tset = new Set(tokens(title));
  const tsizes = sizes(page.title);
  let best = null;
  for (const bi of findBrands(ix, page.brand, page.title)) {
    const bw = new Set(tokens(ix.doc.b[bi]));
    const tw = words(page.title, bw); // page words other than the brand
    for (const n of ix.byBrand.get(bi) || []) {
      const name = ix.doc.p[n][2];
      const ours = words(name, bw);
      if (!ours.length) continue;
      const fwd = ours.filter((w) => has(tset, w)).length / ours.length;
      if (fwd < 0.65) continue;
      const oset = new Set(tokens(name));
      const rev = tw.length ? tw.filter((w) => has(oset, w)).length / tw.length : 1;
      const osz = sizes(name + " " + (ix.doc.p[n][5] || ""));
      if (osz.size && tsizes.size && ![...osz].some((s) => tsizes.has(s))) continue; // different size
      if (tsizes.size && !osz.size) continue; // our price could be for any size: don't claim it
      const sameSize = osz.size > 0 && tsizes.size > 0;
      if (fwd < (sameSize ? 0.65 : 0.75) || rev < (sameSize ? 0.25 : 0.5)) continue;
      const score = fwd * 0.6 + rev * 0.4 + (sameSize ? 0.1 : 0);
      if (!best || score > best.score) best = { n, score, by: "name" };
    }
  }
  return best;
}
