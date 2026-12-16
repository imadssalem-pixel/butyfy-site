"""Price-drop emails (2026-12-16). Runs in the daily build after the prices are updated.

Reads every alert from Supabase (table price_alerts, supabase/price-alerts.sql) with the service key, compares
each one with today's lowest price in data/products.json and emails the visitor (one email per person per day,
listing all their drops) through Resend. An email goes out when today's lowest price is at least 1% under
the price they saw when they set the alert, or under the price of their last email.

Needs (GitHub > Settings > Secrets): SUPABASE_URL (or the variable), SUPABASE_SERVICE_KEY, RESEND_API_KEY.
Optional: ALERT_FROM (default "Butyfy <alerts@butyfy.com>", the domain must be verified in Resend),
ALERT_MAX_EMAILS (default 95: Resend's free plan sends 100 a day). Without the secrets it does nothing.
"""
import html, json, os, sys, urllib.error, urllib.parse, urllib.request
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SKEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
RESEND = os.environ.get("RESEND_API_KEY", "").strip()
FROM = os.environ.get("ALERT_FROM", "").strip() or "Butyfy <alerts@butyfy.com>"
MAX = int(os.environ.get("ALERT_MAX_EMAILS", "95"))
SITE = "https://butyfy.com"
DRY = os.environ.get("ALERT_DRY_RUN") == "1"
CUR = {"US": "$", "CA": "CA$", "UK": "£"}
e = html.escape

TX = {
    "en": {"subj": "Price drop: {n}", "subj_many": "{k} price drops on your Butyfy alerts", "hi": "Good news: a product you follow is cheaper today.",
           "hi_many": "Good news: {k} products you follow are cheaper today.", "now": "now", "was": "was", "at": "at", "shop": "See all prices",
           "foot": "You get this email because you set a price alert on butyfy.com.", "manage": "Manage or stop your alerts",
           "note": "Stores set their own prices, which can change at any time."},
    "fr": {"subj": "Baisse de prix : {n}", "subj_many": "{k} baisses de prix sur vos alertes Butyfy", "hi": "Bonne nouvelle : un produit que vous suivez est moins cher aujourd’hui.",
           "hi_many": "Bonne nouvelle : {k} produits que vous suivez sont moins chers aujourd’hui.", "now": "maintenant", "was": "avant", "at": "chez", "shop": "Voir tous les prix",
           "foot": "Vous recevez cet e-mail car vous avez créé une alerte prix sur butyfy.com.", "manage": "Gérer ou arrêter vos alertes",
           "note": "Les boutiques fixent leurs prix, qui peuvent changer à tout moment."},
    "es": {"subj": "Bajada de precio: {n}", "subj_many": "{k} bajadas de precio en tus alertas de Butyfy", "hi": "Buenas noticias: un producto que sigues está más barato hoy.",
           "hi_many": "Buenas noticias: {k} productos que sigues están más baratos hoy.", "now": "ahora", "was": "antes", "at": "en", "shop": "Ver todos los precios",
           "foot": "Recibes este email porque creaste una alerta de precio en butyfy.com.", "manage": "Gestionar o cancelar tus alertas",
           "note": "Las tiendas fijan sus precios, que pueden cambiar en cualquier momento."},
    "de": {"subj": "Preis gesunken: {n}", "subj_many": "{k} Preissenkungen bei deinen Butyfy-Alarmen", "hi": "Gute Nachricht: Ein Produkt, dem du folgst, ist heute günstiger.",
           "hi_many": "Gute Nachricht: {k} Produkte, denen du folgst, sind heute günstiger.", "now": "jetzt", "was": "vorher", "at": "bei", "shop": "Alle Preise ansehen",
           "foot": "Du bekommst diese E-Mail, weil du auf butyfy.com einen Preisalarm gesetzt hast.", "manage": "Alarme verwalten oder abbestellen",
           "note": "Die Shops legen ihre Preise selbst fest; sie können sich jederzeit ändern."},
}

def money(v, rg):
    return f"{CUR[rg]}{v:,.2f}" if rg in CUR else f"€{v:,.2f}"

def sb(path, method="GET", body=None, extra=None):
    h = {"apikey": SKEY, "Content-Type": "application/json"}
    if SKEY.startswith("eyJ"):  # legacy service_role JWT; the new sb_secret_ keys go in the apikey header only
        h["Authorization"] = f"Bearer {SKEY}"
    h.update(extra or {})
    req = urllib.request.Request(URL + path, method=method, headers=h, data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=60) as r:
        t = r.read().decode()
        return json.loads(t) if t else None

def all_alerts():
    out, step = [], 1000
    while True:
        rows = sb(f"/rest/v1/price_alerts?select=*&order=id&limit={step}&offset={len(out)}")
        out += rows
        if len(rows) < step:
            return out

def emails():
    m, page = {}, 1
    while True:
        d = sb(f"/auth/v1/admin/users?page={page}&per_page=1000")
        users = d.get("users", []) if isinstance(d, dict) else d
        for u in users:
            if u.get("email"):
                m[u["id"]] = u["email"]
        if len(users) < 1000:
            return m
        page += 1

def lowest(p, rg):
    offs = [o for o in (p.get("offers") or {}).get(rg, []) if o.get("price") is not None]
    if not offs:
        return None
    paid = lambda o: any(k in (o.get("url") or "") for k in ("tag=butyfy", "campid=", "awin1.com", "sovrn.co", "celixi.com"))
    return min(offs, key=lambda o: (o["price"], not paid(o)))  # earning stores win ties (Emad 2026-12-16)

def send(to, lang, drops):
    t = TX.get(lang, TX["en"])
    k = len(drops)
    subj = t["subj"].format(n=drops[0]["name"]) if k == 1 else t["subj_many"].format(k=k)
    rows = "".join(
        f'<tr><td style="padding:14px 0;border-top:1px solid #E3E4EE">'
        + (f'<img src="{e(d["image"])}" alt="" width="64" height="64" style="float:left;margin-right:12px;object-fit:contain;border-radius:8px;background:#fff">' if d.get("image") else "")
        + f'<div style="font-size:13px;color:#5C5B73">{e(d["brand"])}</div><div style="font-weight:700;color:#17162B">{e(d["name"])}</div>'
        f'<div style="margin-top:4px"><span style="color:#13795B;font-weight:800;font-size:18px">{e(money(d["now"], d["rg"]))}</span> '
        f'<span style="color:#5C5B73">{t["at"]} {e(d["store"])} · <s>{e(money(d["was"], d["rg"]))}</s> (&minus;{d["pct"]}%)</span></div>'
        f'<a href="{e(d["url"])}" style="display:inline-block;margin-top:8px;padding:9px 16px;border-radius:999px;background:#C42563;color:#fff;text-decoration:none;font-weight:700">{t["shop"]}</a></td></tr>'
        for d in drops)
    body = (f'<div style="font-family:Arial,sans-serif;max-width:560px;margin:0 auto;padding:16px;color:#17162B">'
            f'<div style="font-size:22px;font-weight:800;color:#C42563">Butyfy</div>'
            f'<p style="font-size:16px">{e(t["hi"] if k == 1 else t["hi_many"].format(k=k))}</p><table style="width:100%;border-collapse:collapse">{rows}</table>'
            f'<p style="font-size:12px;color:#5C5B73">{t["note"]}</p><p style="font-size:12px;color:#5C5B73">{t["foot"]} '
            f'<a href="{SITE}/alerts.html" style="color:#C42563">{t["manage"]}</a></p></div>')
    if DRY:
        print("DRY RUN email to", to.split("@")[0][:2] + "***", subj)
        return True
    req = urllib.request.Request("https://api.resend.com/emails", method="POST",
                                 headers={"Authorization": f"Bearer {RESEND}", "Content-Type": "application/json", "User-Agent": "butyfy-alerts"},
                                 data=json.dumps({"from": FROM, "to": [to], "subject": subj, "html": body,
                                                  "headers": {"List-Unsubscribe": f"<{SITE}/alerts.html>"}}).encode())
    try:
        urllib.request.urlopen(req, timeout=60).read()
        return True
    except urllib.error.HTTPError as err:
        print("Resend error", err.code, err.read()[:200])
        return False

def main():
    if not (URL and SKEY and (RESEND or DRY)):
        print("Price alerts: SUPABASE_URL / SUPABASE_SERVICE_KEY / RESEND_API_KEY not set, skipping")
        return
    prods = {p["id"]: p for p in json.load(open("data/products.json", encoding="utf-8"))["products"]}
    alerts = all_alerts()
    who = emails()
    today = date.today().isoformat()
    by_user, base_set = {}, 0
    for a in alerts:
        p = prods.get(a["product_id"])
        if not p or a.get("last_sent") == today:
            continue
        lo = lowest(p, a["region"])
        if not lo:
            continue
        base = a.get("last_price") if a.get("last_price") is not None else a.get("price_at")
        if base is None:  # set from a card without a price: today's price becomes the starting point
            sb(f"/rest/v1/price_alerts?id=eq.{a['id']}", "PATCH", {"last_price": lo["price"]}, {"Prefer": "return=minimal"})
            base_set += 1
            continue
        base = float(base)
        if lo["price"] <= base * 0.99:
            q = urllib.parse.urlencode({"utm_source": "price-alert", "utm_medium": "email"})
            by_user.setdefault(a["user_id"], []).append({
                "id": a["id"], "rg": a["region"], "lang": a.get("lang") or "en", "brand": p["brand"], "name": p["name"], "image": p.get("image"),
                "now": lo["price"], "was": base, "store": lo["source"], "pct": round((1 - lo["price"] / base) * 100),
                "url": f'{SITE}/p/{p["id"]}.html?{q}'})
    sent = 0
    for uid, drops in by_user.items():
        to = who.get(uid)
        if not to or sent >= MAX:
            continue
        drops.sort(key=lambda d: -d["pct"])
        if send(to, drops[0]["lang"], drops[:10]):
            sent += 1
            if not DRY:
                for d in drops[:10]:
                    sb(f"/rest/v1/price_alerts?id=eq.{d['id']}", "PATCH", {"last_price": d["now"], "last_sent": today}, {"Prefer": "return=minimal"})
    print(f"Price alerts: {len(alerts)} alerts, {len(who)} accounts, {sum(len(v) for v in by_user.values())} drops, {sent} emails sent, {base_set} starting prices set")

if __name__ == "__main__":
    main()
