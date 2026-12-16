// Popup: on/off switch, price list status, and the match for the current tab.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const money = (v, cur) => { try { return new Intl.NumberFormat(navigator.language || "en-US", { style: "currency", currency: cur }).format(v); } catch (e) { return v.toFixed(2) + " " + cur; } };

chrome.storage.sync.get("enabled").then(({ enabled = true }) => { $("enabled").checked = enabled; });
$("enabled").addEventListener("change", (e) => chrome.storage.sync.set({ enabled: e.target.checked }));

chrome.runtime.sendMessage({ type: "status" }, (st) => {
  $("status").textContent = st
    ? `Price list from ${st.updated}, ${st.products.toLocaleString()} products. Checked on this device: the pages you visit are never sent anywhere.`
    : "Price list not downloaded yet. Check your connection and try again later.";
});

chrome.tabs.query({ active: true, currentWindow: true }).then(async ([tab]) => {
  if (!tab) return;
  const key = "tab" + tab.id;
  const res = (await chrome.storage.session.get(key))[key];
  if (!res || !res.offers || !res.offers.length) return;
  const c = res.currency;
  const top = res.cheaper
    ? `<p class="k">Cheaper at ${esc(res.cheaper.store)}</p><div class="best">${money(res.cheaper.price, c)}</div><p class="muted">Save ${money(res.cheaper.save, c)} (${res.cheaper.pct}%) vs ${esc(res.store)}</p>`
    : `<p class="k">${res.pagePrice ? "You're on the best price we know" : "Also sold at"}</p>`;
  const rows = res.offers.map((o) => `<div class="row"><span>${esc(o.store)}</span><b>${money(o.price, c)}</b></div>`).join("");
  $("result").innerHTML = `${top}<p class="muted" style="margin:6px 0">${esc(res.brand)} ${esc(res.name)}</p>${rows}<a class="go" href="${esc(res.url.replace("price-box", "popup"))}" target="_blank" rel="noopener">Compare all prices on Butyfy</a>`;
  $("result").hidden = false; $("idle").hidden = true;
});
