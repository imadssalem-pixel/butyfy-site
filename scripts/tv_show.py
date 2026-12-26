"""Butyfy TV Shop talk-show episode (Emad 2026-12-23): two AI hosts in a studio, one asks, one explains.

The hosts come from one HeyGen video on a green background (#00B140), one host per scene, cut to whoever speaks.
This script keys the green out and builds the rest itself, in a home-shopping TV layout (style only, after the
references Emad sent; no footage, logos or music from them):
  0-3 s   Emad's rule: logo + "Stop comparing 10 sites. Find it all in one place." + www.ButyFy.com
  show    our own studio set (lights, cameras, flowers), the speaking host, a stack of info boxes on the left
          (today's product, brand facts / how to use, price today, SHOP ONLINE www.ButyFy.com) and an
          "ALSO ON BUTYFY" box that shows another product with today's prices every 5 seconds
  end     both hosts side by side + www.ButyFy.com
The HeyGen sound is kept. Facts are the brand's own words, attributed ("per CeraVe"); prices are today's build,
with the eBay rule (eBay >30% below Walmart is not shown). AI-generated label on every host frame.

  python scripts/tv_show.py episode.json hosts.mp4 out.mp4
episode.json: {"ep":1,"product_id":"...","rank_note":"...","facts_by":"CeraVe","facts":[..],"how":"...","tip":"...",
               "sara_color":"pink"}  (see data/tv-shop/ep1.json)
"""
import json, os, subprocess, sys
from datetime import date

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(__file__))
import make_videos as mv
import tv_audio as audio
from make_videos import W, H, FPS, PINK, INK, GREEN, ease, sans, serif, wrap

NAVY, CYAN, WHITE = "#20205E", "#14B8E8", "#FFFFFF"
COL_X, COL_W = 26, 410  # left column of info boxes (clear of the hosts' faces and TikTok's right-edge buttons)
PANEL_EVERY = 5.0
END_T = 3.0
EDGE = 10
OPEN_T = 2.0  # show opening after Emad's 3 s brand intro
EBAY_MIN_RATIO = 0.7


# ---------- data ----------
def us_prices(d, p):
    """{store: lowest price} for the US, with the eBay rule applied."""
    out = {}
    for o in p.get("o", {}).get("US", []):
        if isinstance(o, dict) and o.get("price"):
            s, v = o["source"], o["price"]
        elif isinstance(o, list) and len(o) == 2 and o[1]:
            s, v = d["stores"][o[0]][0], o[1]
        else:
            continue
        out[s] = min(v, out.get(s, v))
    ref = out.get("Walmart") or out.get("Amazon") or min((v for s, v in out.items() if s != "eBay"), default=None)
    if "eBay" in out and ref and out["eBay"] < ref * EBAY_MIN_RATIO:
        del out["eBay"]
    return out


def panel_items(d, main_id, n=14):
    """Popular US products with 2+ store prices today (best-seller list first), one per brand."""
    main = next((p["brand"] for p in d["products"] if p["id"] == main_id), None)
    seen, items = {main}, []
    pool = sorted(d["products"], key=lambda p: (not p.get("top"), p.get("rank") or 999))
    for p in pool:
        if p["id"] == main_id or p["brand"] in seen:
            continue
        sp = us_prices(d, p)
        if len(sp) < 2 or max(sp.values()) > 120 or max(sp.values()) > min(sp.values()) * mv.MAX_RATIO:
            continue
        seen.add(p["brand"])
        items.append({"brand": p["brand"], "name": p["name"], "stores": sp})
        if len(items) >= n:
            break
    return items


# ---------- green screen ----------
def key(rgb):
    """RGBA from a green-screen frame (uint8 HxWx3): soft alpha + spill removal."""
    a = rgb.astype(np.int32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = np.maximum(r, b)
    diff = g - m
    alpha = np.clip(255 - (diff - 20) * 255 // 50, 0, 255).astype(np.uint8)  # diff <=20 -> opaque, >=70 -> clear
    out = np.dstack([r, np.minimum(g, m), b]).astype(np.uint8)  # despill: green never above max(r, b)
    return np.dstack([out, alpha])


def bbox(rgba):
    """Person box: rows/columns that are more than 12% opaque (ignores watermark specks and thin edges)."""
    a = rgba[..., 3] > 128
    rows, cols = np.where(a.mean(axis=1) > 0.12)[0], np.where(a.mean(axis=0) > 0.12)[0]
    return (cols.min(), rows.min(), cols.max(), rows.max()) if len(rows) and len(cols) else None


# ---------- studio set (drawn once) ----------
def studio_set():
    im = Image.new("RGB", (W, H))
    px = np.zeros((H, W, 3), np.uint8)
    yy = np.linspace(0, 1, H)[:, None]
    px[..., 0] = (250 - 30 * yy).astype(np.uint8)
    px[..., 1] = (214 - 50 * yy).astype(np.uint8)
    px[..., 2] = (226 - 30 * yy).astype(np.uint8)
    im = Image.fromarray(px)
    d = ImageDraw.Draw(im, "RGBA")
    # back wall arches + shelves
    for cx, col in ((300, (255, 236, 242, 255)), (780, (255, 240, 230, 255))):
        d.rounded_rectangle([cx - 230, 330, cx + 230, 1500], radius=230, fill=col)
    for y in (760, 1030):
        d.rectangle([600, y, 960, y + 14], fill=(226, 170, 190, 255))
        for i, x in enumerate(range(625, 940, 62)):  # plain bottles, no brand
            h = 70 + (i * 37) % 60
            c = [(255, 255, 255, 255), (196, 37, 99, 200), (240, 200, 170, 255), (180, 210, 230, 255)][i % 4]
            d.rounded_rectangle([x, y - h, x + 36, y], radius=10, fill=c)
            d.rectangle([x + 10, y - h - 16, x + 26, y - h], fill=(60, 50, 55, 255))
    # light bulbs along the top
    for x in range(40, W, 70):
        d.ellipse([x - 12, 120, x + 12, 144], fill=(255, 246, 200, 255))
    glow = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for x in range(10, W // 4, 18):
        gd.ellipse([x - 8, 24, x + 8, 40], fill=(255, 240, 180, 120))
    for cx in (40, W // 4 - 40):  # softbox glows top corners
        gd.ellipse([cx - 60, -40, cx + 60, 90], fill=(255, 255, 255, 110))
    im.paste(glow.filter(ImageFilter.GaussianBlur(6)).resize((W, H)), (0, 0), glow.filter(ImageFilter.GaussianBlur(6)).resize((W, H)))
    d = ImageDraw.Draw(im, "RGBA")
    # flowers bottom corners
    for cx, cy in ((140, 1560), (980, 1540)):
        d.rectangle([cx - 50, cy, cx + 50, cy + 150], fill=(255, 255, 255, 255))
        for k, (dx, dy) in enumerate(((-60, -30), (0, -70), (60, -30), (-30, 10), (30, 10), (0, -20))):
            col = [(255, 150, 190, 255), (255, 200, 120, 255), (250, 120, 160, 255)][k % 3]
            d.ellipse([cx + dx - 42, cy + dy - 42, cx + dx + 42, cy + dy + 42], fill=col)
            d.ellipse([cx + dx - 10, cy + dy - 10, cx + dx + 10, cy + dy + 10], fill=(255, 230, 120, 255))
    # floor
    d.rectangle([0, 1500, W, H], fill=(214, 168, 182, 255))
    d.line([(0, 1500), (W, 1500)], fill=(190, 140, 158, 255), width=6)
    return im


def camera(flip=False):
    """Studio camera on a tripod, in front of the set (silhouette)."""
    c = Image.new("RGBA", (330, 560), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    k = (34, 30, 36, 255)
    d.rounded_rectangle([40, 40, 270, 190], radius=24, fill=k)  # body
    d.rectangle([270, 80, 320, 150], fill=k)  # lens
    d.ellipse([300, 74, 330, 156], fill=(70, 80, 100, 255))
    d.rectangle([60, 10, 150, 40], fill=k)  # viewfinder
    d.ellipse([200, 60, 226, 86], fill=(230, 40, 60, 255))  # tally light
    d.rectangle([140, 190, 170, 330], fill=k)
    for x2 in (20, 155, 300):
        d.line([(155, 320), (x2, 560)], fill=k, width=16)
    return c.transpose(Image.FLIP_LEFT_RIGHT) if flip else c


# ---------- overlay boxes ----------
def box(w, title, title_bg, lines, body_bg=WHITE, fg=INK, f=None, tf=None):
    f = f or sans(34, "SemiBold")
    tf = tf or sans(38, "Bold")
    dd = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    wrapped = []
    for ln in lines:
        ff, col = (ln[1], ln[2]) if isinstance(ln, tuple) else (f, fg)
        txt = ln[0] if isinstance(ln, tuple) else ln
        for s in wrap(dd, txt, ff, w - 36, 4):
            wrapped.append((s, ff, col))
    th = 62 if title else 0
    bh = sum(int(ff.size * 1.22) for _, ff, _ in wrapped) + (24 if wrapped else 0)
    im = Image.new("RGBA", (w, th + bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if title:
        d.rounded_rectangle([0, 0, w - 1, th + 14], radius=14, fill=title_bg)
        d.text((w // 2, th // 2 + 2), title, font=tf, fill=WHITE, anchor="mm")
    if wrapped:
        d.rounded_rectangle([0, th, w - 1, th + bh - 1], radius=14, fill=body_bg)
        y = th + 12
        for s, ff, col in wrapped:
            d.text((18, y), s, font=ff, fill=col)
            y += int(ff.size * 1.22)
    return im


def price_lines(sp, big=False):
    rows = sorted(sp.items(), key=lambda t: t[1])[:3]
    out = []
    for i, (s, v) in enumerate(rows):
        f = sans(46 if big and i == 0 else 36, "Bold" if i == 0 else "SemiBold")
        out.append((f"{s}  ${v:,.2f}" + ("  LOWEST" if i == 0 else ""), f, GREEN if i == 0 else INK))
    if rows and rows[0][0] == "eBay":
        out.append(("eBay seller: check the rating", sans(26, "Medium"), "#7A6E66"))
    return out


class Show:
    def __init__(self, spec, host_path, d):
        self.spec = spec
        p = next(x for x in d["products"] if x["id"] == spec["product_id"])
        self.p, self.sp = p, us_prices(d, p)
        assert len(self.sp) >= 2, "main product needs 2+ store prices today"
        self.panel = panel_items(d, p["id"])
        self.set = studio_set().convert("RGBA")
        cams = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cams.alpha_composite(camera(True).resize((220, 372)), (W - 200, 1530))
        cams.alpha_composite(camera(False).resize((200, 340)), (-30, 1570))
        self.cams = cams
        self.scene_path = None
        self.still = mv.cover(Image.open(spec["studio_still"]).convert("RGB")).convert("RGBA") if spec.get("studio_still") else None
        if spec.get("clips"):  # full studio clips (Gemini): no green screen, one clip per script line
            self.load_scenes(spec["clips"])
        else:
            self.load_hosts(host_path)
        self.build_boxes()

    # hosts: read frames, find who speaks (Sara wears the pink suit), scale each host to the same head size
    def load_hosts(self, path):
        probe = subprocess.run([mv.ffmpeg_exe(), "-i", path], capture_output=True, text=True).stderr
        import re
        wh = re.search(r"Video:.*?(\d{3,4})x(\d{3,4})", probe)
        self.hw, self.hh = int(wh.group(1)), int(wh.group(2))
        cmd = [mv.ffmpeg_exe(), "-loglevel", "error", "-i", path, "-vf", f"fps={FPS}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        raw = subprocess.run(cmd, capture_output=True, check=True).stdout
        n = len(raw) // (self.hw * self.hh * 3)
        self.frames = np.frombuffer(raw, np.uint8)[: n * self.hw * self.hh * 3].reshape(n, self.hh, self.hw, 3).copy()
        self.has_audio = "Audio:" in probe
        c = 28  # a screen recording of the player has dark rounded corners: paint them green so they key out
        for ys in (slice(0, c), slice(-c, None)):
            for xs in (slice(0, c), slice(-c, None)):
                blk = self.frames[:, ys, xs]
                blk[blk.max(axis=3) < 90] = (0, 177, 64)
        small = self.frames[:, ::8, ::8].astype(np.int16)
        pink = ((small[..., 0] > 170) & (small[..., 1] < 100) & (small[..., 2] > 100)).mean(axis=(1, 2))
        who = pink > 0.02  # True = Sara
        # smooth: a speaker turn lasts at least 0.5 s
        segs, start = [], 0
        for i in range(1, n + 1):
            if i == n or who[i] != who[start]:
                segs.append([start, i, bool(who[start])])
                start = i
        merged = []
        for s in segs:
            if merged and (s[1] - s[0] < FPS // 2 or merged[-1][2] == s[2]):
                merged[-1][1] = s[1]
            else:
                merged.append(s)
        self.segs = merged
        print("speaker turns:", [(round(a / FPS, 1), round(b / FPS, 1), "Sara" if s else "Mia") for a, b, s in merged])
        # placement per speaker from a sample frame
        self.place = {}
        for a, b, s in merged:
            if s in self.place:
                continue
            fr = key(self.frames[(a + b) // 2])
            bb = bbox(fr)
            x0, y0, x1, y1 = bb
            row = fr[min(y0 + int(self.hh * 0.06), self.hh - 1), :, 3] > 128  # head width just under the top of the hair
            head = max(row.sum(), 1)
            sc = 230 / head  # same head width for both hosts
            cx = (np.where(row)[0].mean()) if row.any() else (x0 + x1) / 2
            self.place[s] = (sc, cx, y0)

    def load_scenes(self, clips):
        """Join the clips into one 1080x1920 30 fps file with their sound; each clip is one speaker turn."""
        ff = mv.ffmpeg_exe()
        out, parts, segs, at = "/tmp/tvshow-scenes.mp4", [], [], 0
        for c in clips:
            probe = subprocess.run([ff, "-i", c["file"]], capture_output=True, text=True).stderr
            import re
            hms = re.search(r"Duration: (\d+):(\d+):([\d.]+)", probe)
            dur = int(hms.group(1)) * 3600 + int(hms.group(2)) * 60 + float(hms.group(3))
            n = int(dur * FPS)
            segs.append([at, at + n, c["who"].lower() == "sara"])
            at += n
            parts.append((c["file"], dur, "Audio:" in probe))
        args, fc = [], ""
        for k, (f, dur, has_a) in enumerate(parts):
            args += ["-i", f]
            fc += (f"[{k}:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,trim=duration={dur:.3f}[v{k}];")
            fc += (f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,atrim=duration={dur:.3f}[a{k}];" if has_a
                   else f"anullsrc=r=44100:cl=stereo,atrim=duration={dur:.3f}[a{k}];")
        fc += "".join(f"[v{k}][a{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=1[v][a]"
        subprocess.run([ff, "-y", "-loglevel", "error", *args, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
                        "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", out], check=True)
        self.scene_path, self.segs, self.n_frames, self.has_audio = out, segs, at, True
        print("scene turns:", [(round(a / FPS, 1), round(b / FPS, 1), "Sara" if s else "Mia") for a, b, s in segs])

    def host_layer(self, i):
        i = min(i, len(self.frames) - 1)
        s = next((seg[2] for seg in self.segs if seg[0] <= i < seg[1]), self.segs[-1][2])
        return self.keyed(self.frames[i], s)

    def keyed(self, frame, s, cx_to=700, top_to=300):
        sc, cx, y0 = self.place[s]
        k = key(frame)
        k[:EDGE, :, 3] = 0  # recordings/exports can have a thin dark border: never show the frame edge
        k[-EDGE:, :, 3] = 0
        k[:, :EDGE, 3] = 0
        k[:, -EDGE:, 3] = 0
        im = Image.fromarray(k, "RGBA")
        im = im.resize((int(self.hw * sc), int(self.hh * sc)), Image.BILINEAR)
        return im, (int(cx_to - cx * sc), int(top_to - y0 * sc))

    def build_boxes(self):
        sp, p, s = self.sp, self.p, self.spec
        day = date.fromisoformat(s.get("date") or date.today().isoformat())  # recorded video: show the price date, never "live"
        self.day, self.day_long = day.strftime("%b %-d").upper(), day.strftime("%B %-d, %Y")
        w = COL_W
        self.b_top = box(w, "TODAY'S PRODUCT", PINK, [(p["brand"].upper(), sans(34, "Bold"), PINK), (p["name"], serif(44, "Bold"), INK)]
                         + ([(s["rank_note"], sans(28, "SemiBold"), NAVY)] if s.get("rank_note") else []))
        self.b_facts = box(w, f"PER {s['facts_by'].upper()}", NAVY, [("\u2022 " + f, sans(32, "SemiBold"), INK) for f in s["facts"]])
        self.b_how = box(w, "HOW TO USE", NAVY, [(s["how"], sans(32, "SemiBold"), INK), ("TIP: " + s["tip"], sans(32, "Bold"), PINK)])
        self.b_price = box(w, "PRICES ON " + self.day, GREEN, price_lines(sp, big=True))
        self.b_shop = box(w, "", PINK, [("SHOP ONLINE", sans(30, "Bold"), WHITE), ("www.ButyFy.com", serif(46, "Bold"), WHITE)], body_bg=PINK)
        self.b_panel = [box(w, "ALSO ON BUTYFY", CYAN, [(it["brand"].upper(), sans(30, "Bold"), PINK), (it["name"], sans(32, "SemiBold"), INK)]
                            + price_lines(it["stores"])) for it in self.panel]
        f = sans(44, "Bold")
        bug = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
        d = ImageDraw.Draw(bug)
        d.rounded_rectangle([26, 20, 560, 104], radius=18, fill=PINK)
        d.text((52, 62), "BUTYFY TV SHOP", font=f, fill=WHITE, anchor="lm")
        d.text((470, 62), f"EP {s['ep']}", font=sans(34, "SemiBold"), fill="#FFE3EE", anchor="lm")
        d.rounded_rectangle([W - 400, 30, W - 26, 94], radius=32, fill=(20, 20, 30, 190))
        d.ellipse([W - 380, 50, W - 356, 74], fill=(30, 200, 110, 255))
        d.text((W - 200, 62), "PRICES ON " + self.day, font=sans(30, "Bold"), fill=WHITE, anchor="mm")
        self.bug = bug
        tick = f"  BUTYFY TV SHOP  \u2022  Real prices checked {self.day_long}  \u2022  Compare prices from different stores  \u2022  www.ButyFy.com  \u2022"
        tf = sans(34, "SemiBold")
        one = Image.new("L", (8000, 66), 0)
        ImageDraw.Draw(one).text((0, 33), tick, font=tf, fill=255, anchor="lm")
        tw = int(np.where(np.array(one).max(axis=0) > 0)[0].max()) + 40  # real drawn width + gap
        band = Image.new("RGB", (tw * 3 + W, 66), INK)
        bd = ImageDraw.Draw(band)
        for k in range(3):
            bd.text((k * tw, 33), tick, font=tf, fill=WHITE, anchor="lm")
        self.tick, self.tw = band, tw

    def seg_index(self, i):
        return next((k for k, seg in enumerate(self.segs) if seg[0] <= i < seg[1]), len(self.segs) - 1)

    # ---------- TV feel: camera angles, moving lights, price reveal ----------
    def lights(self, im, t):
        """Twinkling bulbs and two slow light beams sweeping the set."""
        if not hasattr(self, "_beam"):
            bm = Image.new("RGBA", (120, 480), (0, 0, 0, 0))
            ImageDraw.Draw(bm).polygon([(50, 0), (70, 0), (120, 480), (0, 480)], fill=(255, 250, 225, 70))
            self._beam = bm.filter(ImageFilter.GaussianBlur(10)).resize((480, 1920))
        for k, ph in enumerate((0.0, 2.1)):
            x = int(W / 2 + np.sin(t * 0.7 + ph) * 380) - 240
            im.alpha_composite(self._beam, (x, 0)) if 0 <= x <= W - 480 else im.paste(self._beam, (x, 0), self._beam)
        d = ImageDraw.Draw(im, "RGBA")
        for j, x in enumerate(range(40, W, 70)):
            on = 0.55 + 0.45 * np.sin(t * 5 + j * 1.3)
            d.ellipse([x - 16, 116, x + 16, 148], fill=(255, 240, 170, int(120 * on)))

    def camera_move(self, im, t, k, seg_t):
        """Alternate wide and medium shots by speaker turn, with a slow push-in, like a studio director cutting cameras."""
        if self.scene_path:  # both hosts are in the clip: gentle push-in, closer on whoever speaks every other turn
            sara = self.segs[k][2]
            z = (1.0 if k % 2 == 0 else 1.1) + 0.03 * seg_t / 6
            fx, fy = (W * 0.85 if sara else W * 0.55), H * 0.4
        elif k % 2 == 0:
            z, fx, fy = 1.0 + 0.035 * seg_t / 6, W / 2 + 40 * np.sin(t * 0.3), H / 2
        else:
            z, fx, fy = 1.16 + 0.03 * seg_t / 6, 700, 520
        x0, y0 = fx * (1 - 1 / z), fy * (1 - 1 / z)
        return im.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + W / z, y0 + H / z))

    def reveal(self, t0):
        """Lowest-price banner that slides in at the start of the price answer."""
        lo_s = min(self.sp, key=self.sp.get)
        lo = self.sp[lo_s]
        k = ease(t0 / 0.45)
        if t0 > 3.6:
            k = 1 - ease((t0 - 3.6) / 0.4)
        if k <= 0:
            return None, 0
        v = lo * min(1.0, t0 / 0.9)  # price counts up
        im = Image.new("RGBA", (520, 150), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, 519, 149], radius=30, fill=GREEN)
        d.text((30, 40), "LOWEST PRICE ON " + self.day, font=sans(30, "Bold"), fill="#D9FBE6", anchor="lm")
        d.text((30, 100), f"${v:,.2f} at {lo_s}", font=serif(54, "Bold"), fill=WHITE, anchor="lm")
        return im, k

    def show_frame(self, t, base=None):
        i = int(t * FPS)
        k = self.seg_index(i)
        n = len(self.segs)
        seg_t = t - self.segs[k][0] / FPS
        if base is not None:  # full studio clip: the clip is the picture
            im = base.convert("RGBA")
        else:
            im = self.set.copy()
            self.lights(im, t)
            host, pos = self.host_layer(i)
            im.paste(host, pos, host)
            im.alpha_composite(self.cams)
        im = self.camera_move(im, t, k, seg_t).convert("RGBA")
        # left column: today's product, then facts / how-to by the script line, price, shop online, also-on panel
        mid = self.b_facts if k <= 1 else (self.b_how if k <= 3 else None)
        y = 150
        for b in (self.b_top, mid, self.b_price, self.b_shop):
            if b is None:
                continue
            if b is mid and seg_t < 0.5 and k in (1, 2):  # new info box slides in
                im.paste(b, (COL_X - int((1 - ease(seg_t / 0.5)) * 460), y), b)
            else:
                im.alpha_composite(b, (COL_X, y))
            y += b.height + 14
        if self.b_panel:
            j = int(t // PANEL_EVERY) % len(self.b_panel)
            pb = self.b_panel[j]
            kk = ease((t % PANEL_EVERY) / 0.35)
            py = max(y + 6, 1490 - pb.height)  # sits just above the ticker
            im.paste(pb, (COL_X - int((1 - kk) * 460), py), pb)
        if k == n - 1:  # the price answer
            ban, kk = self.reveal(seg_t)
            if ban is not None:
                im.paste(ban, (450 + int((1 - kk) * 700), 1330), ban)  # between the left boxes and TikTok's buttons
        cap = self.caption(k, seg_t)
        if cap is not None:
            im.alpha_composite(cap, (450, 960))
        im.alpha_composite(self.bug, (0, 20))
        sh = (t * 0.6) % 3  # shine across the show badge every 3 s
        if sh < 0.6:
            d = ImageDraw.Draw(im, "RGBA")
            x = int(26 + sh / 0.6 * 600)
            d.polygon([(x, 40), (x + 40, 40), (x + 10, 124), (x - 30, 124)], fill=(255, 255, 255, 70))
        im = im.convert("RGB")
        x = int(t * 150) % self.tw
        im.paste(self.tick.crop((x, 0, x + W, 66)), (0, 1500))
        ImageDraw.Draw(im).text((W - 30, 150), "AI-generated", font=sans(28, "Medium"), fill=INK, anchor="rs")
        return im

    def caption(self, k, seg_t):
        """On-screen caption of the script line (used when the host video has no sound, and for viewers watching muted)."""
        lines = self.spec.get("lines") or []
        if k >= len(lines):
            return None
        if not hasattr(self, "_caps"):
            self._caps = {}
        if k not in self._caps:
            who = "SARA" if self.segs[k][2] else "MIA"
            f = sans(36, "SemiBold")
            dd = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            ln = wrap(dd, lines[k], f, 560, 5)
            h = 70 + len(ln) * 46
            im = Image.new("RGBA", (600, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([0, 0, 599, h - 1], radius=22, fill=(20, 15, 25, 205))
            d.text((20, 14), who, font=sans(30, "Bold"), fill="#FF8FB8" if who == "SARA" else "#8FE3FF")
            y = 58
            for s_ in ln:
                d.text((20, y), s_, font=f, fill=WHITE)
                y += 46
            self._caps[k] = im
        im = self._caps[k]
        kk = ease(seg_t / 0.3)
        if kk >= 1:
            return im
        out = im.copy()
        out.putalpha(out.getchannel("A").point(lambda a: int(a * kk)))
        return out

    def opening(self, t):
        """2 s show opening: the studio zooms out behind the show title, light sweep."""
        if self.still is not None:  # picture of both hosts in the studio (ChatGPT image, invented adults)
            im = self.still.copy()
        else:
            im = self.set.copy()
            self.lights(im, t + 10)
            im.alpha_composite(self.cams)
        z = 1.35 - 0.35 * ease(t / OPEN_T)
        x0, y0 = W / 2 * (1 - 1 / z), H * 0.45 * (1 - 1 / z)
        im = im.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + W / z, y0 + H / z)).convert("RGBA")
        sh = Image.new("RGBA", (W, H), (25, 10, 20, int(150 * (1 - ease(t / OPEN_T)) + 60)))
        im.alpha_composite(sh)
        d = ImageDraw.Draw(im)
        k = ease(t / 0.5)
        y = int((1080 if self.still is not None else 720) - (1 - k) * 80)  # under the hosts' faces
        d.rounded_rectangle([90, y, W - 90, y + 250], radius=40, fill=PINK)
        d.text((W // 2, y + 95), "BUTYFY", font=serif(120, "Black"), fill=WHITE, anchor="mm")
        d.text((W // 2, y + 200), "TV SHOP", font=sans(70, "Bold"), fill="#FFE3EE", anchor="mm")
        if t > 0.6:
            kk = ease((t - 0.6) / 0.4)
            d.text((W // 2, y + 330), f"EPISODE {self.spec['ep']}", font=sans(52, "Bold"), fill=(255, 255, 255, int(255 * kk)), anchor="mm")
            d.text((W // 2, y + 400), f"{self.p['brand']} {self.p['name']}", font=sans(40, "SemiBold"), fill=(255, 227, 238, int(255 * kk)), anchor="mm")
        x = int(-300 + ease(t / OPEN_T) * (W + 600))  # light sweep
        d2 = ImageDraw.Draw(im, "RGBA")
        d2.polygon([(x, y), (x + 90, y), (x - 10, y + 250), (x - 100, y + 250)], fill=(255, 255, 255, 80))
        return im.convert("RGB")

    def end_frame(self, t):
        if self.still is not None:  # both hosts side by side
            z = 1.0 + 0.04 * t / END_T
            x0, y0 = W * 0.7 * (1 - 1 / z), H * 0.35 * (1 - 1 / z)
            im = self.still.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + W / z, y0 + H / z))
        elif self.scene_path:  # last studio frame (both hosts are in every Gemini clip)
            im = self.last.convert("RGBA")
        else:
            im = self.set.copy()
            a = next(seg for seg in self.segs if not seg[2])
            b = next(seg for seg in self.segs if seg[2])
            for (seg, cx) in ((a, 330), (b, 760)):
                hl, pos = self.keyed(self.frames[seg[1] - 2], seg[2], cx_to=cx, top_to=380)
                im.paste(hl, pos, hl)
            im.alpha_composite(self.cams)
        im.alpha_composite(self.bug, (0, 20))
        d = ImageDraw.Draw(im)
        k = ease(t / 0.5)
        y = int(1180 + (1 - k) * 60)
        d.rounded_rectangle([110, y, W - 110, y + 150], radius=75, fill=PINK)
        d.text((W // 2, y + 75), "www.ButyFy.com", font=serif(84, "Bold"), fill=WHITE, anchor="mm")
        d.rounded_rectangle([140, y + 175, W - 140, y + 255], radius=40, fill=(255, 255, 255, 235))
        d.text((W // 2, y + 215), "Compare prices from different stores", font=sans(38, "SemiBold"), fill=INK, anchor="mm")
        im = im.convert("RGB")
        ImageDraw.Draw(im).text((W - 30, 150), "AI-generated", font=sans(28, "Medium"), fill=INK, anchor="rs")
        return im

    def render(self, host_path, out):
        p = self.p
        intro = mv.Video({"brand": p["brand"], "name": p["name"], "stores": self.sp, "cat": p.get("cat", ""), "image": "", "kind": "gap"}, 0)
        show_t = (self.n_frames if self.scene_path else len(self.frames)) / FPS
        if self.scene_path:
            host_path = self.scene_path
            rd = subprocess.Popen([mv.ffmpeg_exe(), "-loglevel", "error", "-i", self.scene_path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
        lead = mv.INTRO + OPEN_T
        total = lead + show_t + END_T
        # sound: our own music bed (made here, no licence needed) + light effects, under the hosts' voices
        cues = [(mv.INTRO, "whoosh"), (lead, "whoosh")]
        cues += [(lead + tt, "tick") for tt in np.arange(PANEL_EVERY, show_t, PANEL_EVERY)]
        cues += [(lead + self.segs[-1][0] / FPS, "ding"), (lead + show_t, "whoosh")]
        mus = "/tmp/tvshow-music.wav"
        sfx = "/tmp/tvshow-sfx.wav"
        audio.music(total, mus)
        audio.effects(total, cues, sfx)
        D = int(lead * 1000)
        voice_in = ["-i", host_path] if self.has_audio else ["-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=r=44100:cl=stereo"]
        fc = (f"[1:a]adelay={D}|{D},apad,asplit=2[v1][v2];[2:a]volume=0.55[m];"
              f"[m][v1]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=350[md];"
              f"[v2][md][3:a]amix=inputs=3:normalize=0:duration=longest,alimiter=limit=0.95[a]")
        cmd = [mv.ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               *voice_in, "-i", mus, "-i", sfx, "-filter_complex", fc,
               "-map", "0:v", "-map", "[a]", "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
        pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(int(total * FPS)):
            t = i / FPS
            if t < mv.INTRO:
                f = intro.frame(t)
            elif t < lead:
                f = self.opening(t - mv.INTRO)
            elif t < lead + show_t:
                base = None
                if self.scene_path:
                    raw = rd.stdout.read(W * H * 3)
                    if len(raw) == W * H * 3:
                        self.last = Image.frombytes("RGB", (W, H), raw)
                    base = self.last
                f = self.show_frame(t - lead, base)
            else:
                f = self.end_frame(t - lead - show_t)
            if self.spec.get("sample_mark"):
                d = ImageDraw.Draw(f)
                d.rounded_rectangle([W // 2 - 260, 1760, W // 2 + 260, 1830], radius=16, fill="#D0021B")
                d.text((W // 2, 1795), self.spec["sample_mark"], font=sans(36, "Bold"), fill=WHITE, anchor="mm")
            pr.stdin.write(f.tobytes())
        pr.stdin.close()
        pr.wait()


def main():
    spec_path, host_path, out = sys.argv[1:4]
    spec = json.load(open(spec_path))
    d = json.load(open(os.environ.get("BUTYFY_DATA", "dist/data/products.json")))
    Show(spec, host_path, d).render(host_path, out)
    print("wrote", out)


if __name__ == "__main__":
    main()
