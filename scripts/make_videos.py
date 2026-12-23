"""Daily short vertical videos for TikTok and YouTube Shorts (Emad 2026-12-21 picked "Short videos for TikTok/YouTube").

Runs in the build workflow after growth_pages.py. Reads dist/growth/posts.json (real prices from today's build)
and writes:
  dist/videos/<day>-1.mp4   "Same product, different price" (same pick as today's Bluesky post)
  dist/videos/<day>-2.mp4   a viral product with today's cheapest store
  dist/videos/index.html    private download page (noindex, not in the sitemap) with a caption to copy for each video

1080x1920, 30 fps, about 12 seconds, silent audio track: add a trending sound inside TikTok / YouTube when uploading
(that helps reach more than a fixed music bed, and avoids music licensing). Needs ffmpeg (system ffmpeg, or pip package imageio-ffmpeg).
"""
import html, json, os, shutil, subprocess, sys, urllib.request
from datetime import date
from io import BytesIO

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(__file__))
from make_pins import serif, sans, wrap  # same fonts and text wrapping as the Pinterest pins

W, H, FPS = 1080, 1920, 30
PINK, INK, CREAM, GREEN, MUTED = "#C42563", "#1F1A17", "#F7EFE8", "#1E8E4E", "#7A6E66"
OUT = "dist/videos"
MAX_RATIO = 2.5

def ffmpeg_exe():
    """System ffmpeg, else the static build from the imageio-ffmpeg pip package (GitHub's ubuntu-latest has no ffmpeg)."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3

def photo(url):
    if url.startswith("http"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ButyfyBot/1.0)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return Image.open(BytesIO(r.read())).convert("RGB")
        except Exception as ex:
            print(f"  no photo ({ex})")
    elif url and os.path.exists(url):  # local file (tests)
        return Image.open(url).convert("RGB")
    return None

def centered(d, y, lines, f, fill):
    for ln in lines:
        d.text((W // 2, y), ln, font=f, fill=fill, anchor="ma")
        y += int(f.size * 1.18)
    return y

SYM = "$"  # set per video (US $, UK £, Europe €)
WHERE = {"US": "", "UK": " in the UK", "EU": " in Europe"}

def money(v):
    return f"{SYM}{v:,.2f}"

BG_DIR = "data/video-bg"  # AI lifestyle photos (ChatGPT, invented adults), named <cat>-NN.jpg: skin, makeup, hair, body, frag

LOGO = "data/butyfy-logo.png"
CLIP_HOOK = 3.2  # with an AI clip, the hook text plays over the clip's next seconds (phone -> cream)
INTRO = 3.0  # Emad 2026-12-22: brand message + logo + www.ButyFy.com in the first 3 seconds

def cover(im):
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))

def clip_frames(path, seconds):
    """Frames (1080x1920, 30 fps) from the start of an AI clip; loops if the clip is shorter."""
    n = int(seconds * FPS)
    cmd = [ffmpeg_exe(), "-loglevel", "error", "-i", path, "-t", str(seconds), "-vf",
           f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    size = W * H * 3
    frames = [Image.frombytes("RGB", (W, H), raw[i:i + size]) for i in range(0, len(raw) - size + 1, size)]
    return [frames[i % len(frames)] for i in range(n)] if frames else None

def lifestyle_bg(cat, seed):
    """AI lifestyle clip (.mp4) or photo for the opening, same category (or any-NN). None if there is none.
    Returns ("clip", [frames]) or ("photo", image)."""
    if not os.path.isdir(BG_DIR):
        return None
    files = sorted(f for f in os.listdir(BG_DIR) if f.lower().endswith((".jpg", ".jpeg", ".png", ".mp4")))
    pool = [f for f in files if f.startswith(f"{cat}-") or f.startswith("any-")]
    if not pool:
        return None
    clips = [f for f in pool if f.endswith(".mp4")]
    pick = (clips or pool)[seed % len(clips or pool)]
    path = os.path.join(BG_DIR, pick)
    if pick.endswith(".mp4"):
        try:
            fr = clip_frames(path, INTRO + CLIP_HOOK)
            return ("clip", fr) if fr else None
        except Exception as ex:
            print(f"  clip {pick} unreadable ({ex})")
            return None
    return ("photo", cover(Image.open(path).convert("RGB")))

class Video:
    def __init__(self, item, seed=0):
        self.it = item
        self.bg = lifestyle_bg(item.get("cat", ""), seed)
        sp = item["stores"]
        lo = min(sp.values())
        self.rows = sorted(((s, v) for s, v in sp.items() if v <= lo * MAX_RATIO), key=lambda t: t[1])[:4]
        self.lo, self.hi = self.rows[0][1], self.rows[-1][1]
        self.save = self.hi - self.lo
        self.img = photo(item.get("image", ""))
        self.scenes = self.build_scenes()

    # ----- static layers, drawn once -----
    def intro(self):
        """Text layer for the first 3 seconds (transparent when there is an AI background)."""
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0) if self.bg else (196, 37, 99, 255))
        if self.bg:
            fade = Image.new("L", (1, H))
            for yy in range(H):
                top = max(0.0, 1 - yy / (H * 0.62))
                bot = max(0.0, (yy - H * 0.7) / (H * 0.3))
                fade.putpixel((0, yy), int(215 * min(1.0, max(top, bot) * 1.25)))
            shade = Image.new("RGBA", (W, H), (20, 10, 15, 255))
            shade.putalpha(fade.resize((W, H)))
            im.alpha_composite(shade)
        d = ImageDraw.Draw(im)
        if os.path.exists(LOGO):
            lg = Image.open(LOGO).convert("RGBA").crop((230, 110, 960, 300))  # trim the white margin
            lg = lg.resize((560, round(560 * lg.height / lg.width)))
            card = Image.new("RGBA", (lg.width + 80, lg.height + 50), (0, 0, 0, 0))
            ImageDraw.Draw(card).rounded_rectangle([0, 0, card.width - 1, card.height - 1], radius=40, fill="#FFFFFF")
            card.alpha_composite(lg, (40, 25))
            im.alpha_composite(card, ((W - card.width) // 2, 150))
        y = centered(d, 420, ["Stop comparing", "10 sites."], serif(118, "Black"), "#FFFFFF")
        centered(d, y + 24, ["Find it all in one place."], sans(62, "SemiBold"), "#FFE3EE")
        d.rounded_rectangle([150, H - 330, W - 150, H - 190], radius=70, fill=PINK)
        d.text((W // 2, H - 260), "www.ButyFy.com", font=serif(84, "Bold"), fill="#FFFFFF", anchor="mm")
        if self.bg:
            d.text((W - 40, H - 60), "AI-generated", font=sans(26, "Medium"), fill=(255, 255, 255, 170), anchor="rs")
        return im

    def hook(self):
        clip = bool(self.bg and self.bg[0] == "clip")
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)) if clip else Image.new("RGB", (W, H), PINK)
        if clip:
            fade = Image.new("L", (1, H))
            for yy in range(H):
                fade.putpixel((0, yy), int(215 * min(1.0, max(0.0, 1 - yy / (H * 0.55)) * 1.3)))
            shade = Image.new("RGBA", (W, H), (20, 10, 15, 255))
            shade.putalpha(fade.resize((W, H)))
            im.alpha_composite(shade)
        d = ImageDraw.Draw(im)
        where = WHERE.get(self.it.get("region", "US"), "")
        if self.it["kind"] == "viral":
            top, big, sub = "TikTok made me buy it…", f"but where is it cheapest{where}?", self.it.get("label") or self.it["brand"]
        elif self.it["kind"] == "pick":
            top = "Featured." if self.it.get("featured") else "Today's pick."
            big = f"Where is it cheapest{where}?" if len(self.rows) > 1 else f"Today's price{where}"
            sub = self.it["brand"]
        elif len(self.rows) > 1:
            top, big, sub = f"Same product{where}.", f"{money(self.save)} difference.", "Which store would you pick?"
        else:
            top, big, sub = "Before you buy:", "check the price.", self.it["brand"]
        y = 170 if clip else 640
        y = centered(d, y, wrap(d, top, sans(70, "SemiBold"), W - 160, 2), sans(70, "SemiBold"), "#FFFFFF")
        y = centered(d, y + 30, wrap(d, big, serif(124, "Black"), W - 140, 3), serif(124, "Black"), "#FFFFFF")
        centered(d, y + 50, wrap(d, sub, sans(52, "Medium"), W - 200, 2), sans(52, "Medium"), "#FFE3EE")
        return im

    def product(self):
        im = Image.new("RGB", (W, H), CREAM)
        d = ImageDraw.Draw(im)
        d.text((W // 2, 200), self.it["brand"].upper(), font=sans(46, "Bold"), fill=PINK, anchor="ma")
        centered(d, 280, wrap(d, self.it["name"], serif(76, "Bold"), W - 160, 3), serif(76, "Bold"), INK)
        card = Image.new("RGB", (860, 860), "#FFFFFF")
        if self.img:
            p = self.img.copy()
            p.thumbnail((760, 760))
            card.paste(p, ((860 - p.width) // 2, (860 - p.height) // 2))
        else:
            cd = ImageDraw.Draw(card)
            cd.text((430, 430), self.it["brand"][:1].upper(), font=serif(400, "Black"), fill="#EAD9CC", anchor="mm")
        mask = Image.new("L", card.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, 859, 859], radius=48, fill=255)
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle([110, 720, 970, 1580], radius=48, fill=(0, 0, 0, 40))
        im.paste(Image.alpha_composite(im.convert("RGBA"), shadow.filter(ImageFilter.GaussianBlur(24))).convert("RGB"))
        im.paste(card, (110, 700), mask)
        d.text((W // 2, 1690), "Prices checked today", font=sans(44, "Medium"), fill=MUTED, anchor="ma")
        return im

    def prices_bg(self):
        im = Image.new("RGB", (W, H), CREAM)
        d = ImageDraw.Draw(im)
        d.text((W // 2, 230), "Today's prices", font=serif(96, "Black"), fill=INK, anchor="ma")
        d.text((W // 2, 360), self.it["brand"], font=sans(48, "SemiBold"), fill=PINK, anchor="ma")
        return im

    def row(self, i, s, v):
        r = Image.new("RGBA", (900, 190), (0, 0, 0, 0))
        d = ImageDraw.Draw(r)
        best = i == 0
        d.rounded_rectangle([0, 0, 899, 189], radius=36, fill="#FFFFFF", outline=GREEN if best else "#EAD9CC", width=8 if best else 3)
        d.text((50, 95), s, font=sans(60, "SemiBold"), fill=INK, anchor="lm")
        d.text((850, 95), money(v), font=sans(72, "Bold"), fill=GREEN if best else INK, anchor="rm")
        if best and len(self.rows) > 1:
            tw = d.textlength(s, font=sans(60, "SemiBold"))
            x = 50 + tw + 24
            d.rounded_rectangle([x, 66, x + 190, 124], radius=29, fill=GREEN)
            d.text((x + 95, 95), "LOWEST", font=sans(30, "Bold"), fill="#FFFFFF", anchor="mm")
        return r

    def saving(self):
        im = Image.new("RGBA", (W, 320), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if len(self.rows) > 1:
            pct = round(self.save / self.hi * 100)
            d.text((W // 2, 40), f"Save {money(self.save)}", font=serif(120, "Black"), fill=PINK, anchor="ma")
            d.text((W // 2, 200), f"{pct}% less for the same product", font=sans(50, "Medium"), fill=INK, anchor="ma")
        else:
            d.text((W // 2, 40), f"Today at {self.rows[0][0]}", font=serif(96, "Black"), fill=PINK, anchor="ma")
        if self.rows[0][0] == "eBay":
            d.text((W // 2, 275), "Marketplace seller: check the rating", font=sans(38, "Regular"), fill=MUTED, anchor="ma")
        return im

    def cta(self):
        im = Image.new("RGB", (W, H), INK)
        d = ImageDraw.Draw(im)
        if os.path.exists(LOGO):
            lg = Image.open(LOGO).convert("RGBA").crop((230, 110, 960, 300))
            lg = lg.resize((640, round(640 * lg.height / lg.width)))
            card = Image.new("RGBA", (lg.width + 90, lg.height + 60), (0, 0, 0, 0))
            ImageDraw.Draw(card).rounded_rectangle([0, 0, card.width - 1, card.height - 1], radius=44, fill="#FFFFFF")
            card.alpha_composite(lg, (45, 30))
            im.paste(card, ((W - card.width) // 2, 620), card)
        d.rounded_rectangle([150, 1000, W - 150, 1150], radius=75, fill=PINK)
        d.text((W // 2, 1075), "www.ButyFy.com", font=serif(84, "Bold"), fill="#FFFFFF", anchor="mm")
        centered(d, 1220, wrap(d, f"Search \u201c{self.it['brand']}\u201d", sans(48, "Medium"), W - 200, 2), sans(48, "Medium"), "#C9BBB0")
        return im

    def build_scenes(self):
        self.L = {"intro": self.intro(), "hook": self.hook(), "product": self.product(), "prices": self.prices_bg(), "cta": self.cta(),
                  "rows": [self.row(i, s, v) for i, (s, v) in enumerate(self.rows)], "saving": self.saving()}
        n = len(self.rows)
        clip = bool(self.bg and self.bg[0] == "clip")
        self.t_intro, self.t_hook, self.t_prod = INTRO, (CLIP_HOOK if clip else 2.0), 2.6
        self.t_price = 1.0 + 0.45 * n + 2.4
        self.t_cta = 1.6
        return self.t_intro + self.t_hook + self.t_prod + self.t_price + self.t_cta

    # ----- one frame -----
    def frame(self, t):
        L = self.L
        if t < self.t_intro:
            k = ease(t / 0.5)
            if self.bg and self.bg[0] == "clip":
                im = self.bg[1][min(int(t * FPS), len(self.bg[1]) - 1)].convert("RGBA")
            elif self.bg:
                s = 1.0 + 0.06 * (t / self.t_intro)  # slow push-in on a still photo
                b = self.bg[1].resize((int(W * s), int(H * s)))
                x, y = (b.width - W) // 2, (b.height - H) // 3
                im = b.crop((x, y, x + W, y + H)).convert("RGBA")
            else:
                im = Image.new("RGBA", (W, H), PINK)
            txt = L["intro"].copy()
            if k < 1:
                txt.putalpha(txt.getchannel("A").point(lambda a: int(a * k)))
            im.alpha_composite(txt, (0, int((1 - k) * 30)))
            return im.convert("RGB")
        t -= self.t_intro
        if t < self.t_hook and self.bg and self.bg[0] == "clip":
            fr = self.bg[1]
            im = fr[min(int((self.t_intro + t) * FPS), len(fr) - 1)].convert("RGBA")
            txt = L["hook"].copy()
            k = ease(t / 0.4)
            if k < 1:
                txt.putalpha(txt.getchannel("A").point(lambda a: int(a * k)))
            im.alpha_composite(txt)
            return im.convert("RGB")
        if t < self.t_hook:
            s = 1.08 - 0.08 * ease(t / 0.5)
            im = L["hook"].resize((int(W * s), int(H * s)))
            return im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
        t -= self.t_hook
        if t < self.t_prod:
            s = 1.0 + 0.05 * (t / self.t_prod)  # slow zoom
            im = L["product"].resize((int(W * s), int(H * s)))
            x, y = (im.width - W) // 2, (im.height - H) // 2
            return im.crop((x, y, x + W, y + H))
        t -= self.t_prod
        if t < self.t_price:
            im = L["prices"].copy().convert("RGBA")
            y0 = 520
            for i, r in enumerate(L["rows"]):
                k = ease((t - 0.5 - 0.45 * i) / 0.4)
                if k > 0:
                    x = int(90 + (1 - k) * 700)
                    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    layer.paste(r, (x, y0 + i * 220))
                    if k < 1:
                        layer.putalpha(layer.getchannel("A").point(lambda a: int(a * k)))
                    im.alpha_composite(layer)
            k = ease((t - 0.6 - 0.45 * len(L["rows"])) / 0.5)
            if k > 0:
                sv = L["saving"].copy()
                sv.putalpha(sv.getchannel("A").point(lambda a: int(a * k)))
                im.alpha_composite(sv, (0, min(H - 360, y0 + len(L["rows"]) * 220 + 60) + int((1 - k) * 60)))
            return im.convert("RGB")
        t -= self.t_price
        s = 1.06 - 0.06 * ease(t / 0.5)
        im = L["cta"].resize((int(W * s), int(H * s)))
        x, y = (im.width - W) // 2, (im.height - H) // 2
        return im.crop((x, y, x + W, y + H))

    def render(self, path):
        n = int(self.scenes * FPS)
        cmd = [ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", path]
        pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(n):
            f = self.frame(i / FPS)
            pr.stdin.write(f.tobytes())
        pr.stdin.close()
        pr.wait()
        self.L["product"].save(path.replace(".mp4", "-cover.jpg"), quality=85)  # cover image for uploads

CAT_TAG = {"skin": "#skincare", "makeup": "#makeup", "hair": "#haircare", "body": "#bodycare", "frag": "#perfume"}
REGION_TAG = {"UK": " #beautyuk #ukbeauty", "EU": " #beautyeurope"}

def caption(it):
    cat = CAT_TAG.get(it.get("cat"), "#beauty")
    if it["kind"] == "viral":
        tags = f"#tiktokmademebuyit #beautytok #viralbeauty {cat} #beautydeals"
    elif it["kind"] == "gap":
        tags = f"#beautytok {cat} #beautydeals #pricecheck"
    else:
        tags = f"#beautytok {cat} #beautydeals"
    tags += REGION_TAG.get(it.get("region"), "")
    lines = it["text"].split("\n")
    body = "\n".join(l for l in lines if not l.startswith("#"))
    return f"{body}\nCompare prices from different stores, free, at butyfy.com (search \u201c{it['brand']}\u201d)\n{tags}"

def page(made):
    e = html.escape
    cards = "".join(
        f'<section><h2>{e({"UK": "UK", "EU": "Europe"}.get(it.get("region"), "USA"))} · {e(it["brand"])}</h2><video src="{e(fn)}" controls playsinline preload="metadata" poster="{e(fn.replace(".mp4", "-cover.jpg"))}"></video>'
        f'<p><a class="btn" href="{e(fn)}" download>Download video</a> <a class="btn alt" href="{e(fn.replace(".mp4", "-cover.jpg"))}" download>Cover image</a></p>'
        f'<textarea readonly rows="7">{e(caption(it))}</textarea><button onclick="navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent=\'Copied\'">Copy caption</button></section>'
        for i, (fn, it) in enumerate(made))
    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>Today's Butyfy videos</title>
<style>body{{font-family:system-ui,sans-serif;max-width:560px;margin:0 auto;padding:20px;background:#F7EFE8;color:#1F1A17}}
h1{{font-size:26px}}section{{background:#fff;border-radius:16px;padding:16px;margin:18px 0}}video{{width:100%;border-radius:12px;background:#000}}
textarea{{width:100%;box-sizing:border-box;font:15px system-ui;padding:10px;border-radius:10px;border:1px solid #ddd}}
.btn,button{{display:inline-block;background:#C42563;color:#fff;border:0;border-radius:999px;padding:10px 18px;font:600 15px system-ui;text-decoration:none;margin:6px 6px 6px 0;cursor:pointer}}.alt{{background:#1F1A17}}</style></head>
<body><h1>Today&rsquo;s videos ({date.today().strftime("%b %d")})</h1>
<p>New videos every day from real prices. Upload to TikTok and YouTube Shorts, add a trending sound, paste the caption.</p>{cards}</body></html>'''

def main():
    fn = sys.argv[1] if len(sys.argv) > 1 else "dist/growth/posts.json"
    if not os.path.exists(fn):
        print("No posts.json: skipping videos"); return
    items = json.load(open(fn, encoding="utf-8"))
    day = date.today().toordinal()
    def pick(region, kinds):
        pool = [i for i in items if i.get("region", "US") == region and i["kind"] in kinds and i.get("stores")]
        return pool[day % len(pool)] if pool else None
    # US: price gap + viral (same as Bluesky). UK and Europe: one each, a price gap if there is one, else a viral pick or best seller.
    plan = [("1", pick("US", {"gap"})), ("2", pick("US", {"viral"})),
            ("uk", pick("UK", {"gap"}) or pick("UK", {"viral", "pick"})), ("eu", pick("EU", {"gap"}) or pick("EU", {"viral", "pick"}))]
    os.makedirs(OUT, exist_ok=True)
    made = []
    global SYM
    for tag, it in plan:
        if not it:
            print(f"  no {tag} video today: not enough prices for that region")
            continue
        SYM = it.get("symbol", "$")
        name = f"{date.today().isoformat()}-{tag}.mp4"
        try:
            Video(it, day + len(made)).render(os.path.join(OUT, name))
            made.append((name, it))
        except Exception as ex:
            print(f"  video {tag} failed: {ex}")
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page(made))
    print(f"Videos: {len(made)} made in {OUT}/ (download page /videos/)")
    # Copy of today's files + captions in the log, so the daily "send me links" task can read them (Emad 2026-12-21)
    print("=====VIDEOS-BEGIN=====")
    print(json.dumps([{"file": f"https://butyfy.com/videos/{n}", "cover": f"https://butyfy.com/videos/{n.replace('.mp4', '-cover.jpg')}",
                       "region": it.get("region", "US"), "brand": it["brand"], "caption": caption(it)} for n, it in made], ensure_ascii=False))
    print("=====VIDEOS-END=====")

if __name__ == "__main__":
    main()
