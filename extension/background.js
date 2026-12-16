// Butyfy price checker: background service worker.
// Downloads Butyfy's public price list once a day and matches store pages against it here, on the
// device. Nothing about the pages a person visits is sent anywhere.
import { prepare, findMatch } from "./match.js";

const DATA_URL = "https://butyfy.com/ext/v1/prices.json";
const SITE = "https://butyfy.com";
const MAX_AGE = 20 * 60 * 60 * 1000; // refresh after 20 hours
const CURRENCY = { US: "USD", CA: "CAD", UK: "GBP", DE: "EUR", FR: "EUR", ES: "EUR", IT: "EUR", NL: "EUR", IE: "EUR", EU: "EUR" };

let index = null;
let loading = null;

async function load(force) {
  const st = await chrome.storage.local.get(["prices", "fetchedAt"]);
  const fresh = st.prices && Date.now() - (st.fetchedAt || 0) < MAX_AGE;
  if (!force && fresh) {
    if (!index || index.doc.updated !== st.prices.updated || index.fetchedAt !== st.fetchedAt) {
      index = prepare(st.prices); index.fetchedAt = st.fetchedAt;
    }
    return index;
  }
  try {
    const r = await fetch(DATA_URL, { cache: "no-cache" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const doc = await r.json();
    if (doc.v !== 1 || !Array.isArray(doc.p)) throw new Error("unknown format");
    const fetchedAt = Date.now();
    await chrome.storage.local.set({ prices: doc, fetchedAt });
    index = prepare(doc); index.fetchedAt = fetchedAt;
  } catch (e) {
    console.warn("Butyfy: price list download failed", e);
    if (st.prices && !index) { index = prepare(st.prices); index.fetchedAt = st.fetchedAt; }
  }
  return index;
}
function getIndex(force) {
  if (!loading) loading = load(force).finally(() => { loading = null; });
  return loading;
}

function lookup(ix, page) {
  const m = findMatch(ix, page);
  if (!m) return null;
  const [id, bi, name, , regs] = ix.doc.p[m.n];
  const region = regs[page.region] ? page.region : null;
  if (!region) return null;
  const currency = CURRENCY[region];
  const offers = regs[region].map(([s, price]) => ({ store: ix.doc.src[s], price }));
  const here = (page.store || "").toLowerCase();
  const others = offers.filter((o) => o.store.toLowerCase() !== here).sort((a, b) => a.price - b.price);
  const pagePrice = page.price > 0 && (!page.currency || page.currency === currency) ? page.price : null;
  let cheaper = null;
  if (pagePrice && others.length && others[0].price <= pagePrice - Math.max(0.25, pagePrice * 0.01)) {
    cheaper = { ...others[0], save: Math.round((pagePrice - others[0].price) * 100) / 100,
      pct: Math.round((1 - others[0].price / pagePrice) * 100) };
  }
  const utm = `utm_source=chrome-extension&utm_medium=price-box&utm_campaign=${encodeURIComponent(page.store || "store")}`;
  return {
    id, brand: ix.doc.b[bi], name, region, currency, pagePrice, store: page.store,
    offers: others.slice(0, 3), cheaper, url: `${SITE}/p/${id}.html?${utm}`,
  };
}

async function setBadge(tabId, res) {
  if (tabId === undefined) return;
  const text = res && res.cheaper ? "$" : "";
  await chrome.action.setBadgeBackgroundColor({ tabId, color: "#13795B" }).catch(() => {});
  await chrome.action.setBadgeText({ tabId, text }).catch(() => {});
}

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (msg && msg.type === "lookup") {
    (async () => {
      const { enabled = true } = await chrome.storage.sync.get("enabled");
      const ix = await getIndex();
      const res = enabled && ix ? lookup(ix, msg.page) : null;
      const tabId = sender.tab && sender.tab.id;
      if (tabId !== undefined) {
        await chrome.storage.session.set({ ["tab" + tabId]: res ? { ...res, at: Date.now() } : null }).catch(() => {});
      }
      await setBadge(tabId, res);
      reply(res);
    })();
    return true; // async reply
  }
  if (msg && msg.type === "status") {
    (async () => {
      const ix = await getIndex();
      reply(ix ? { updated: ix.doc.updated, products: ix.doc.p.length } : null);
    })();
    return true;
  }
  if (msg && msg.type === "refresh") {
    getIndex(true).then((ix) => reply(ix ? { updated: ix.doc.updated, products: ix.doc.p.length } : null));
    return true;
  }
});

chrome.tabs.onRemoved.addListener((tabId) => { chrome.storage.session.remove("tab" + tabId).catch(() => {}); });
chrome.runtime.onInstalled.addListener(() => { getIndex(true); });
chrome.runtime.onStartup.addListener(() => { getIndex(); });
