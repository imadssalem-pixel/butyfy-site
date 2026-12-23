"""Daily Pinterest pins from real Butyfy prices, published through an RSS feed.

Runs in the build workflow after build_site.py. It writes:
  dist/pins/<day>-<n>.jpg   1000x1500 pin images (2:3, Pinterest's recommended size)
  dist/pins/feed.xml        RSS feed; Pinterest's "Auto-publish from RSS" turns each new item into a pin

Each day from START gets PER_DAY pins, chosen by a fixed rotation so the same day always gives the
same pins (stable URLs and GUIDs between builds). Pin types:
  price  - "Same product, different price": one product's US prices across stores, cheapest in green
  guide  - a guide's top picks with today's lowest US price for each
Only products with real prices are used; nothing is invented.
"""
import datetime as dt
import glob
import hashlib
import html
import json
import os
import re

from PIL import Image, ImageDraw, ImageFont

SITE = "https://butyfy.com"
START = dt.date(2026, 12, 11)   # first day of the feed: Pinterest only pins items it has not seen
PER_DAY = 4
KEEP_DAYS = 30                  # items kept in the feed
AHEAD = 35                      # days of future pins made now, for Pinterest's scheduled CSV upload
BOARD = "Beauty Buying Guides"  # Pinterest board the CSV pins go to
POST_HOURS = (13, 15, 17, 19)   # UTC publish times (US morning to afternoon)
W, H = 1000, 1500
FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")

# Palette: soft "clean girl" neutrals with the Butyfy pink accent; cheapest price in green like the site.
PALETTES = [
    {"bg": "#F7EFE8", "card": "#FFFFFF", "ink": "#1F1A17", "muted": "#7A6E66", "accent": "#C42563", "band": "#EAD9CC"},
    {"bg": "#F4E6EA", "card": "#FFFFFF", "ink": "#2A1A20", "muted": "#7D6870", "accent": "#C42563", "band": "#E8CBD4"},
    {"bg": "#EDF0E8", "card": "#FFFFFF", "ink": "#1D2219", "muted": "#6C7364", "accent": "#C42563", "band": "#D9E0CF"},
    {"bg": "#1F1A17", "card": "#2C2622", "ink": "#FFF8F2", "muted": "#C9BBB0", "accent": "#E0457F", "band": "#3A322D"},
]
GREEN = "#1E8E4E"


def font(name, size, weight):
    f = ImageFont.truetype(os.path.join(FONT_DIR, name), size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def serif(size, w="Bold"):
    return font("Playfair.ttf", size, w)


def sans(size, w="Medium"):
    return font("DMSans.ttf", size, w)


def wrap(draw, text, f, width, max_lines=4):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if draw.textlength(t, font=f) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while lines[-1] and draw.textlength(lines[-1] + "…", font=f) > width:
            lines[-1] = lines[-1][:-1]
        lines[-1] = lines[-1].rstrip() + "…"
    return lines


def fit_title(draw, text, width, max_lines, sizes=(96, 86, 76, 68, 60, 54)):
    for s in sizes:
        f = serif(s, "Bold")
        lines = wrap(draw, text, f, width, 99)
        if len(lines) <= max_lines:
            return f, lines
    f = serif(sizes[-1], "Bold")
    return f, wrap(draw, text, f, width, max_lines)


REGION_ORDER = [("US", "$", "US"), ("UK", "£", "UK"), ("CA", "C$", "Canada"), ("DE", "€", "Germany"),
                ("FR", "€", "France"), ("ES", "€", "Spain"), ("IT", "€", "Italy"), ("NL", "€", "Netherlands"),
                ("IE", "€", "Ireland"), ("EU", "€", "Europe")]
SYM = {r: s for r, s, _ in REGION_ORDER}
LABEL = {r: l for r, _, l in REGION_ORDER}


def money(v, region="US"):
    return f"{SYM.get(region, '$')}{v:,.2f}"


def footer(d, pal, label):
    d.rectangle([0, H - 120, W, H], fill=pal["accent"])
    d.text((70, H - 60), "butyfy.com", font=serif(46, "Bold"), fill="#FFFFFF", anchor="lm")
    d.text((W - 70, H - 60), label, font=sans(30, "SemiBold"), fill="#FFFFFF", anchor="rm")


def pill(d, x, y, text, f, fg, bg):
    tw = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + tw + 44, y + 58], radius=29, fill=bg)
    d.text((x + 22, y + 29), text, font=f, fill=fg, anchor="lm")
    return tw + 44


def best_region(p, min_stores=1):
    """First region (US, UK, CA, then Europe) with at least min_stores priced stores, else None."""
    for r, _, _ in REGION_ORDER:
        if len(us_prices(p, r)) >= min_stores:
            return r
    return None


def us_prices(p, region="US"):
    best = {}
    for o in p.get("offers", {}).get(region, []):
        if (o.get("trust") or {}).get("check"):
            continue  # seller or price flagged by smart_prices.py: never feature it on a pin
        if o.get("price") is not None and o.get("source"):
            try:
                v = float(o["price"])
            except (TypeError, ValueError):
                continue
            # under 3 (any currency) is almost always a sample or mini size, not the product
            if v >= 3 and (o["source"] not in best or v < best[o["source"]]):
                best[o["source"]] = v
    return sorted(best.items(), key=lambda kv: kv[1])


def price_pin(p, region, pal):
    rows = us_prices(p, region)[:5]
    lo, hi = rows[0][1], rows[-1][1]
    save = hi - lo
    pct = round(save / hi * 100) if hi else 0
    img = Image.new("RGB", (W, H), pal["bg"])
    d = ImageDraw.Draw(img)
    x0 = 70
    pill(d, x0, 80, "PRICE CHECK", sans(28, "Bold"), "#FFFFFF", pal["accent"])
    # Hook first: the saving, big
    d.text((x0, 170), f"Save {money(save, region)}", font=serif(120, "Black"), fill=pal["accent"])
    d.text((x0, 330), f"{pct}% less for the same product", font=sans(42, "Medium"), fill=pal["ink"])
    name = f"{p.get('brand', '')} {p['name']}".strip()
    f, lines = fit_title(d, name, W - 2 * x0, 3, (64, 58, 52, 48))
    y = 420
    for ln in lines:
        d.text((x0, y), ln, font=f, fill=pal["ink"])
        y += int(f.size * 1.18)
    y += 30
    row_h = 112
    d.rounded_rectangle([x0 - 10, y, W - x0 + 10, y + row_h * len(rows) + 30], radius=36, fill=pal["card"])
    y += 15
    for i, (src, v) in enumerate(rows):
        cy = y + row_h // 2
        cheapest = i == 0
        sf = sans(46, "SemiBold" if cheapest else "Medium")
        d.text((x0 + 40, cy), src, font=sf, fill=pal["ink"], anchor="lm")
        d.text((W - x0 - 40, cy), money(v, region), font=sans(54, "Bold"), fill=GREEN if cheapest else pal["ink"], anchor="rm")
        if cheapest:
            pill(d, x0 + 60 + d.textlength(src, font=sf), cy - 29, "LOWEST", sans(24, "Bold"), "#FFFFFF", GREEN)
        if i < len(rows) - 1:
            d.line([x0 + 40, y + row_h, W - x0 - 40, y + row_h], fill=pal["band"], width=2)
        y += row_h
    d.text((x0, H - 170), f"{LABEL[region]} prices checked " + dt.date.today().strftime("%b %-d, %Y") + ". Prices change.",
           font=sans(28, "Regular"), fill=pal["muted"])
    footer(d, pal, "Compare before you buy")
    return img


def unit_text(price, size, region):
    if not size or not size.get("v"):
        return ""
    if region in ("US", "CA"):
        oz = size["v"] / (28.3495 if size.get("u") == "g" else 29.5735)
        return f'{money(price / oz, region)} per {"oz" if size.get("u") == "g" else "fl oz"}'
    return f'{money(price / size["v"] * 100, region)} per 100 {size.get("u", "ml")}'


def drop_pin(p, info, pal):
    region, o = info
    deal = o["deal"]
    img = Image.new("RGB", (W, H), pal["bg"])
    d = ImageDraw.Draw(img)
    x0 = 70
    pill(d, x0, 80, "PRICE DROP", sans(28, "Bold"), "#FFFFFF", GREEN)
    if deal.get("drop"):
        d.text((x0, 160), f"-{deal['drop']}%", font=serif(210, "Black"), fill=pal["accent"])
        sub = f"below its usual {money(deal['usual'], region)}"
    else:
        d.text((x0, 170), "Lowest price", font=serif(120, "Black"), fill=pal["accent"])
        d.text((x0, 300), "in 90 days", font=serif(120, "Black"), fill=pal["accent"])
        sub = "from Butyfy's own price tracking"
    y = 450
    d.text((x0, y), sub, font=sans(44, "Medium"), fill=pal["ink"])
    y += 100
    f, lines = fit_title(d, f"{p.get('brand', '')} {p['name']}".strip(), W - 2 * x0, 3, (72, 64, 58, 52))
    for ln in lines:
        d.text((x0, y), ln, font=f, fill=pal["ink"])
        y += int(f.size * 1.18)
    y += 40
    d.rounded_rectangle([x0 - 10, y, W - x0 + 10, y + 260], radius=36, fill=pal["card"])
    d.text((x0 + 40, y + 50), "Now", font=sans(36, "Medium"), fill=pal["muted"])
    d.text((x0 + 40, y + 100), money(float(o["price"]), region), font=sans(110, "Bold"), fill=GREEN)
    d.text((W - x0 - 40, y + 95), f"at {o['source']}", font=sans(44, "SemiBold"), fill=pal["ink"], anchor="ra")
    ut = unit_text(float(o["price"]), p.get("size"), region)
    if ut:
        d.text((W - x0 - 40, y + 160), ut, font=sans(34, "Medium"), fill=pal["muted"], anchor="ra")
    d.text((x0, H - 170), f"{LABEL[region]} price checked " + dt.date.today().strftime("%b %-d, %Y") + ". Prices change.",
           font=sans(28, "Regular"), fill=pal["muted"])
    footer(d, pal, "Compare stores")
    return img


def guide_pin(g, picks, pal):
    img = Image.new("RGB", (W, H), pal["bg"])
    d = ImageDraw.Draw(img)
    x0 = 70
    pill(d, x0, 80, "BEAUTY GUIDE", sans(28, "Bold"), "#FFFFFF", pal["accent"])
    f, lines = fit_title(d, g["title"], W - 2 * x0, 3, (84, 76, 68, 60, 54))
    y = 190
    for ln in lines:
        d.text((x0, y), ln, font=f, fill=pal["ink"])
        y += int(f.size * 1.15)
    y += 40
    d.text((x0, y), "Top picks · lowest price today", font=sans(34, "SemiBold"), fill=pal["muted"])
    y += 70
    room = H - 200 - y
    rows = picks[: max(1, min(5, room // 140))]
    row_h = min(150, room // max(1, len(rows)))
    for i, (p, src, v, rg) in enumerate(rows):
        d.rounded_rectangle([x0 - 10, y, W - x0 + 10, y + row_h - 18], radius=28, fill=pal["card"])
        cy = y + (row_h - 18) // 2
        d.text((x0 + 30, cy), str(i + 1), font=serif(64, "Black"), fill=pal["accent"], anchor="lm")
        name = f"{p.get('brand', '')} {p['name']}".strip()
        nf = sans(34, "SemiBold")
        nl = wrap(d, name, nf, W - 2 * x0 - 330, 2)
        ty = cy - (len(nl) * 42) // 2 - 4
        for ln in nl:
            d.text((x0 + 110, ty), ln, font=nf, fill=pal["ink"])
            ty += 42
        d.text((W - x0 - 30, cy - 18), money(v, rg), font=sans(44, "Bold"), fill=GREEN, anchor="rm")
        d.text((W - x0 - 30, cy + 26), src if rg == "US" else f"{src} · {rg}", font=sans(26, "Medium"), fill=pal["muted"], anchor="rm")
        y += row_h
    footer(d, pal, "Full guide + all stores")
    return img


def load_guides():
    out = []
    for path in sorted(glob.glob("pages/guide-*.md")):
        raw = open(path, encoding="utf-8").read()
        m = re.search(r"^title:\s*(.+)$", raw, re.M)
        if not m:
            continue
        slug = os.path.basename(path)[:-3]
        ids = list(dict.fromkeys(re.findall(r'href="/?p/([^"]+)\.html"', raw)))
        out.append({"slug": slug, "title": m.group(1).strip(), "ids": ids})
    return out


def candidates():
    prods = json.load(open("data/products.json", encoding="utf-8"))["products"]
    by_id = {p["id"]: p for p in prods}
    pool = []
    # Guide pins: need at least 3 priced picks
    for g in load_guides():
        picks = []
        for pid in g["ids"]:
            p = by_id.get(pid)
            rg = best_region(p) if p else None
            if rg:
                r = us_prices(p, rg)
                picks.append((p, r[0][0], r[0][1], rg))
        if len(picks) >= 3:
            pool.append(("guide", g["slug"], g, picks))
    # Price pins: 2+ stores priced in one region and a real spread (>= 15% and >= 3 in that currency).
    # Spreads over 70% are skipped: usually a different size or a used item, not a real saving.
    price = []
    for p in prods:
        if len(p["name"]) > 70:
            continue
        for rg, _, _ in REGION_ORDER:
            r = us_prices(p, rg)
            if len(r) >= 2:
                gap = r[-1][1] - r[0][1]
                if gap >= 3 and 0.15 <= gap / r[-1][1] <= 0.7:
                    price.append((gap / r[-1][1], p, rg))
                break
    # Price-drop pins from Butyfy's own price history (smart_prices.py), never a "fake sale"
    drops = []
    for p in prods:
        if len(p["name"]) > 70:
            continue
        for rg, _, _ in REGION_ORDER:
            for o in p.get("offers", {}).get(rg, []):
                dl = o.get("deal") or {}
                if o.get("price") and not dl.get("fake") and not (o.get("trust") or {}).get("check") and (
                        (dl.get("drop") or 0) >= 10 and dl.get("usual") or dl.get("low90")):
                    drops.append(((dl.get("drop") or 5), p, (rg, o)))
                    break
            else:
                continue
            break
    drops.sort(key=lambda t: -t[0])
    for _, p, info in drops[:200]:
        pool.append(("drop", p["id"], p, info))
    price.sort(key=lambda t: -t[0])
    # one product per brand first, so pins do not repeat a brand back to back
    seen, ordered, rest = set(), [], []
    for _, p, rg in price:
        (rest if p.get("brand") in seen else ordered).append((p, rg))
        seen.add(p.get("brand"))
    for p, rg in (ordered + rest)[:400]:
        pool.append(("price", p["id"], p, rg))
    return pool


def pick_for_day(pool, day):
    """Fixed rotation: 1 guide pin + 3 price pins a day (all price pins if no guide has prices)."""
    guides = [c for c in pool if c[0] == "guide"]
    pr = [c for c in pool if c[0] == "price"]
    dr = [c for c in pool if c[0] == "drop"]
    prices = [x for pair in zip(pr, dr) for x in pair] + pr[len(dr):] + dr[len(pr):]  # alternate the two kinds
    n = (day - START).days
    out = []
    n_guides = 1 if len(prices) >= 3 * 7 else PER_DAY   # few price pins: fill the day with guides
    for j in range(min(n_guides, len(guides))):
        out.append(guides[(n * n_guides + j) % len(guides)])
    k = PER_DAY - len(out)
    for j in range(min(k, len(prices))):
        out.append(prices[(n * k + j) % len(prices)])
    return out


def describe(kind, obj, extra):
    if kind == "drop":
        rg, o = extra
        dl = o["deal"]
        what = f"{dl['drop']}% below its usual {money(dl['usual'], rg)}" if dl.get("drop") else "its lowest price in 90 days"
        return (f"{obj.get('brand', '')} {obj['name']} is {money(float(o['price']), rg)} at {o['source']}, {what}. "
                "Tracked by Butyfy. Compare prices from different stores before you buy. #beautydeals #skincare #budgetbeauty")
    if kind == "guide":
        best = extra[0]
        return (f"{obj['title']}. Our top picks with today's lowest prices, from "
                f"{best[1]} at {money(best[2], best[3])}. Compare prices from different stores on Butyfy before you buy. "
                "#beauty #skincare #beautytips #budgetbeauty")
    r = us_prices(obj, extra)
    return (f"{obj.get('brand', '')} {obj['name']}: {r[0][0]} {money(r[0][1], extra)} vs {r[-1][0]} {money(r[-1][1], extra)}. "
            f"Same product, {len(r)} stores. Compare prices on Butyfy before you buy. "
            "#beautydeals #skincare #makeup #budgetbeauty")


def main():
    if not os.path.isdir("dist"):
        print("make_pins: no dist/, run build_site.py first")
        return
    pool = candidates()
    print("make_pins: available " + ", ".join(f"{k} {sum(c[0] == k for c in pool)}" for k in ("guide", "price", "drop")))
    os.makedirs("dist/pins", exist_ok=True)
    today = dt.date.today()
    first = max(START, today - dt.timedelta(days=KEEP_DAYS - 1))
    items = []
    day = first
    last = today + dt.timedelta(days=AHEAD)
    while day <= last and pool:
        for i, (kind, key, obj, extra) in enumerate(pick_for_day(pool, day)):
            h = int(hashlib.md5(f"{day}{key}".encode()).hexdigest(), 16)
            pal = PALETTES[h % len(PALETTES)]
            img = {"guide": guide_pin, "price": price_pin, "drop": drop_pin}[kind](obj, extra, pal)
            fn = f"{day.isoformat()}-{i + 1}.jpg"
            img.save(f"dist/pins/{fn}", "JPEG", quality=88, optimize=True)
            if kind == "guide":
                title, link = obj["title"], f"{SITE}/{key}.html"
            elif kind == "drop":
                title, link = f"{obj.get('brand', '')} {obj['name']}: price drop".strip(), f"{SITE}/p/{key}.html"
            else:
                title, link = f"{obj.get('brand', '')} {obj['name']}: compare prices".strip(), f"{SITE}/p/{key}.html"
            items.append({"title": title[:100], "link": link + "?utm_source=pinterest&utm_medium=rss",
                          "desc": describe(kind, obj, extra)[:500], "img": f"{SITE}/pins/{fn}",
                          "guid": f"{SITE}/pins/{fn}",
                          "date": dt.datetime.combine(day, dt.time(POST_HOURS[i % len(POST_HOURS)], 0), dt.timezone.utc),
                          "kw": "budget beauty, beauty deals, skincare, price comparison"})
        day += dt.timedelta(days=1)
    items.sort(key=lambda it: it["date"], reverse=True)
    # Pinterest no longer offers RSS auto-publish (Dec 2026), so future pins go in a CSV for
    # Settings > Import content > Upload .csv: "Publish date" in the future schedules each pin.
    import csv
    with open("dist/pins/upcoming.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["Title", "Media URL", "Pinterest board", "Thumbnail", "Description", "Link", "Publish date", "Keywords"])
        for it in sorted(items, key=lambda it: it["date"]):
            if it["date"].date() > today:
                wr.writerow([it["title"], it["img"], BOARD, "", it["desc"], it["link"].replace("utm_medium=rss", "utm_medium=csv"),
                             it["date"].strftime("%Y-%m-%dT%H:%M:%S"), it["kw"]])
    items = [it for it in items if it["date"].date() <= today]  # the RSS feed only lists pins up to today
    e = lambda s: html.escape(s, quote=True)
    rss = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">', "<channel>",
           "<title>Butyfy beauty price checks</title>", f"<link>{SITE}/</link>",
           "<description>Daily beauty price comparisons and buying guides from Butyfy.</description>"]
    for it in items:
        rss += ["<item>", f"<title>{e(it['title'])}</title>", f"<link>{e(it['link'])}</link>",
                f"<description>{e(it['desc'])}</description>",
                f'<guid isPermaLink="false">{e(it["guid"])}</guid>',
                f"<pubDate>{it['date'].strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate>",
                f'<enclosure url="{e(it["img"])}" type="image/jpeg" length="0"/>',
                f'<media:content url="{e(it["img"])}" medium="image" type="image/jpeg" width="{W}" height="{H}"/>',
                "</item>"]
    rss += ["</channel>", "</rss>"]
    open("dist/pins/feed.xml", "w", encoding="utf-8").write("\n".join(rss))
    print(f"make_pins: {len(items)} pins in feed ({first} to {today}), upcoming.csv to {last}")


if __name__ == "__main__":
    main()
