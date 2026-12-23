"""Butyfy TV Shop: a daily TV home-shopping style episode for TikTok (Emad 2026-12-23: "make like TV shows", "TV Shop").

One product per episode, real store prices from today's build (dist/growth/posts.json), preferring stores that pay us.
Structure (about 22 s, 1080x1920):
  0-3 s   Emad's rule: logo + "Stop comparing 10 sites. Find it all in one place." + www.ButyFy.com, with the show badge
  host    AI presenter in a studio (data/video-bg/host-NN.mp4, made in Gemini, reused daily) + "Today on TV Shop" lower third
  product product photo + name in a TV frame
  board   game-show price board: stores flip in one by one, then "LOWEST TODAY"
  end     www.ButyFy.com + "Search <brand>"
A news-style ticker runs along the bottom and the AI-generated label stays on while the host is on screen.
The host never says she used the product and gives no reviews: on-screen text is prices and facts only.
Writes dist/videos/<day>-tvshop.mp4 (+ -cover.jpg) and dist/videos/tvshop.json (caption).
"""
import json, os, sys
from datetime import date

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(__file__))
import make_videos as mv
from make_videos import W, H, FPS, PINK, INK, CREAM, GREEN, ease, centered, sans, serif, wrap

SHOW = "Butyfy TV Shop"
START = date(2026, 12, 23)  # episode 1
HOST_T = 4.0  # host on screen after the 3 s intro
EARNING = ("eBay", "Amazon")  # plus any joined Awin store (not Walmart, which doesn't pay yet)
TICKER = "  BUTYFY TV SHOP  \u2022  Real prices checked today  \u2022  Prices from different stores  \u2022  www.ButyFy.com  \u2022"


def host_frames(seconds):
    d = mv.BG_DIR
    clips = sorted(f for f in os.listdir(d) if f.startswith("host-") and f.endswith(".mp4")) if os.path.isdir(d) else []
    if not clips:
        return None
    pick = clips[(date.today() - START).days % len(clips)]
    try:
        return mv.clip_frames(os.path.join(d, pick), seconds)
    except Exception as ex:
        print(f"  host clip {pick} unreadable ({ex})")
        return None


def studio_bg():
    """Fallback studio backdrop when there is no host clip yet."""
    im = Image.new("RGB", (W, H), "#2A1420")
    d = ImageDraw.Draw(im)
    for i in range(0, H, 6):
        k = i / H
        d.line([(0, i), (W, i)], fill=(int(42 + 120 * k), int(20 + 18 * k), int(32 + 40 * k)))
    for x in (120, W - 120):
        d.rectangle([x - 8, 200, x + 8, H - 300], fill="#FF8FB8")
    return im


class Episode(mv.Video):
    def __init__(self, item, ep):
        self.ep = ep
        self.host = host_frames(mv.INTRO + HOST_T)
        super().__init__(item, 0)
        self.bg = ("clip", self.host) if self.host else ("photo", studio_bg())
        self.scenes = self.build_scenes()

    def badge(self):
        im = Image.new("RGBA", (W, 130), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([40, 30, 470, 110], radius=20, fill=PINK)
        d.ellipse([66, 56, 94, 84], fill="#FFFFFF")
        d.text((112, 70), "TV SHOP", font=sans(46, "Bold"), fill="#FFFFFF", anchor="lm")
        d.text((330, 70), f"EP {self.ep}", font=sans(34, "SemiBold"), fill="#FFE3EE", anchor="lm")
        d.rounded_rectangle([W - 330, 40, W - 40, 100], radius=30, fill=(0, 0, 0, 150))
        d.text((W - 185, 70), "LIVE PRICES", font=sans(32, "Bold"), fill="#FFFFFF", anchor="mm")
        return im

    def lower_third(self):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        y = H - 640
        d.rectangle([0, y, W * 0.62, y + 80], fill=PINK)
        d.text((50, y + 40), "TODAY ON TV SHOP", font=sans(42, "Bold"), fill="#FFFFFF", anchor="lm")
        d.rectangle([0, y + 80, W, y + 360], fill=(255, 255, 255, 235))
        d.text((50, y + 110), self.it["brand"].upper(), font=sans(40, "Bold"), fill=PINK)
        ln = wrap(d, self.it["name"], serif(64, "Bold"), W - 100, 2)
        yy = y + 165
        for s in ln:
            d.text((50, yy), s, font=serif(64, "Bold"), fill=INK)
            yy += 76
        return im

    def ticker(self, t):
        if not hasattr(self, "_tick"):
            f = sans(36, "SemiBold")
            tw = int(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(TICKER, font=f))
            band = Image.new("RGB", (tw * 2 + W, 74), INK)
            d = ImageDraw.Draw(band)
            for k in range(3):
                d.text((k * tw, 37), TICKER, font=f, fill="#FFFFFF", anchor="lm")
            self._tick, self._tw = band, tw
        x = int(t * 160) % self._tw
        return self._tick.crop((x, 0, x + W, 74))

    def prices_bg(self):
        im = Image.new("RGB", (W, H), "#2A1420")
        d = ImageDraw.Draw(im)
        for i in range(0, H, 6):
            k = i / H
            d.line([(0, i), (W, i)], fill=(int(42 + 90 * k), int(20 + 10 * k), int(32 + 30 * k)))
        d.rounded_rectangle([60, 170, W - 60, 440], radius=40, fill=PINK)
        d.text((W // 2, 205), "PRICE BOARD", font=serif(96, "Black"), fill="#FFFFFF", anchor="ma")
        d.text((W // 2, 350), self.it["brand"], font=sans(48, "SemiBold"), fill="#FFE3EE", anchor="ma")
        return im

    def saving(self):
        im = Image.new("RGBA", (W, 320), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([140, 10, W - 140, 150], radius=70, fill=GREEN)
        d.text((W // 2, 80), f"LOWEST TODAY: {self.rows[0][0]}", font=sans(56, "Bold"), fill="#FFFFFF", anchor="mm")
        if len(self.rows) > 1:
            d.text((W // 2, 190), f"{mv.money(self.save)} less than the highest price", font=sans(48, "Medium"), fill="#FFFFFF", anchor="ma")
        if self.rows[0][0] == "eBay":
            d.text((W // 2, 262), "Marketplace seller: check the rating", font=sans(36, "Regular"), fill="#E9D6DE", anchor="ma")
        return im

    def build_scenes(self):
        if not hasattr(self, "ep"):  # first call from Video.__init__, before the host clip is set
            return 0
        total = super().build_scenes()
        self.t_hook = HOST_T
        self.L["badge"], self.L["lower"] = self.badge(), self.lower_third()
        return self.t_intro + self.t_hook + self.t_prod + self.t_price + self.t_cta

    def frame(self, t):
        T = t
        if self.t_intro <= t < self.t_intro + self.t_hook:  # host segment
            tt = t - self.t_intro
            if self.host:
                im = self.host[min(int(t * FPS), len(self.host) - 1)].convert("RGBA")
            else:
                im = self.bg[1].convert("RGBA")
            k = ease((tt - 0.3) / 0.5)
            low = self.L["lower"]
            if k > 0:
                layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                layer.alpha_composite(low, (int(-(1 - k) * W), 0))
                im.alpha_composite(layer)
            im = im.convert("RGB")
        else:
            im = super().frame(t)
        im = im.convert("RGBA")
        if T < self.scenes - self.t_cta:  # show badge from the first frame
            im.alpha_composite(self.L["badge"], (0, 0))
        im = im.convert("RGB")
        im.paste(self.ticker(T), (0, H - 74))
        if T < self.t_intro + self.t_hook and self.host:
            ImageDraw.Draw(im).text((W - 30, H - 96), "AI-generated", font=sans(26, "Medium"), fill="#FFFFFF", anchor="rs")
        return im


def pick(posts):
    """US product at 2+ stores, with a photo, lowest price at a store that pays us; rotates daily."""
    def earns(s):
        return s in EARNING or s not in ("Walmart", "Celixi", "iHerb")
    pool = [p for p in posts if p.get("region", "US") == "US" and p.get("stores") and len(p["stores"]) >= 2 and p.get("image")]
    def honest(sp):  # Emad 2026-12-22: eBay more than 30% below Walmart (else the cheapest other store) is not shown
        ref = sp.get("Walmart") or min((v for s, v in sp.items() if s != "eBay"), default=None)
        return not ("eBay" in sp and ref and sp["eBay"] < ref * 0.7)
    pool = [p for p in pool if honest(p["stores"]) and max(p["stores"].values()) <= 120]
    good = [p for p in pool if earns(min(p["stores"], key=p["stores"].get))] or pool
    if not good:
        return None
    return good[(date.today() - START).days % len(good)]


def caption(it, ep):
    lo_s = min(it["stores"], key=it["stores"].get)
    note = " (check the seller rating)" if lo_s == "eBay" else ""
    return (f"{SHOW}, episode {ep}: {it['brand']} {it['name']}\n"
            f"Lowest price today: ${it['stores'][lo_s]:,.2f} at {lo_s}{note}\n"
            f"Compare prices from different stores, free, at butyfy.com (search \u201c{it['brand']}\u201d)\n"
            f"#tvshop #beautytok {mv.CAT_TAG.get(it.get('cat'), '#beauty')} #beautydeals #pricecheck")


def main():
    posts = json.load(open("dist/growth/posts.json"))
    it = pick(posts)
    if not it:
        print("TV Shop: no product today")
        return
    ep = (date.today() - START).days + 1
    mv.SYM = "$"
    os.makedirs(mv.OUT, exist_ok=True)
    out = os.path.join(mv.OUT, f"{date.today().isoformat()}-tvshop.mp4")
    Episode(it, ep).render(out)
    cap = caption(it, ep)
    json.dump({"file": out, "caption": cap}, open(os.path.join(mv.OUT, "tvshop.json"), "w"), ensure_ascii=False)
    print(f"TV Shop episode {ep}: {it['brand']} -> {out}\n{cap}")


if __name__ == "__main__":
    main()
