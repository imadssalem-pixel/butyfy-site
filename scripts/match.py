"""Is a store listing the same product as ours? Used by the Walmart and eBay steps.

Cheapest-by-brand matching put a $3.97 travel-size CeraVe cream on the 16 oz page, so a listing
now has to contain most of our product name's words, and the same size when our name has one.
"""
import re

STOP = {"the", "and", "for", "with", "of", "a", "an", "to", "in", "by", "new", "pack", "oz", "fl", "ml", "g", "ct", "count"}
SIZE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(fl\.?\s*oz|oz|ml|g|gr|l|ct|count)\b", re.I)


def words(s):
    return [w for w in re.findall(r"[a-z0-9]+", (s or "").lower().replace("'", "").replace("’", "")) if w not in STOP and not w.isdigit()]


def sizes(s):
    out = set()
    for n, u in SIZE.findall(s or ""):
        v = float(n.replace(",", "."))
        u = u.lower().replace(" ", "").replace(".", "")
        if u in ("floz", "oz"):
            out.add(("oz", round(v, 1))); out.add(("ml", round(v * 29.57 / 5) * 5))
        elif u == "ml":
            out.add(("ml", round(v / 5) * 5)); out.add(("oz", round(v / 29.57, 1)))
        else:
            out.add((u, v))
    return out


def score(brand, name, title):
    """0..1: share of our name's words found in the listing title; 0 if sizes clash or brand missing."""
    t = " " + " ".join(re.findall(r"[a-z0-9]+", (title or "").lower().replace("'", "").replace("’", ""))) + " "
    b = " ".join(re.findall(r"[a-z0-9]+", brand.lower().replace("'", "").replace("’", "")))
    if b and f" {b} " not in t and b.replace(" ", "") not in t.replace(" ", ""):
        return 0.0
    ours = [w for w in words(name) if w not in b.split()]
    if not ours:
        return 0.5
    tw = set(t.split())
    s = sum(1 for w in ours if w in tw or (len(w) > 4 and w[:-1] in tw) or (w + "s") in tw) / len(ours)
    mine, theirs = sizes(name), sizes(title)
    if mine and theirs and not (mine & theirs):
        return 0.0  # different size (travel size, value pack...)
    return s


def best(brand, name, items, title, price, min_score=0.6):
    """The listing that matches our product best (ties: cheapest), or None."""
    scored = [(score(brand, name, title(i)), i) for i in items]
    scored = [(s, i) for s, i in scored if s >= min_score]
    if not scored:
        return None
    return max(scored, key=lambda si: (round(si[0], 2), -price(si[1])))[1]


# Emad 2026-12-22: compare the same product in the same size, brand new, one item. A listing whose
# title says it is a travel size, sample, tester, multi-pack, set or used is not the same product
# (unless our own product name says so too).
ODD = re.compile(r"\b(used|pre-owned|open box|tester|samples?|minis?|travel(?: size)?|deluxe sample|lot of|empty|damaged|"
                 r"no box|compatible with|bundle|set of|gift set|kit|value pack|(?:[2-9]|\d{2,})\s*-?\s*(?:pack|pk|count|ct)|pack of \d+|\(\d+ pack\)|x\s?[2-9]|[2-9]\s?x)(?!\w)", re.I)


def odd_item(name, title):
    """True when the listing title is a travel size, pack, set, tester or used item and our name is not."""
    mine = {m.group(0).lower() for m in ODD.finditer(name or "")}
    return any(m.group(0).lower() not in mine for m in ODD.finditer(title or ""))


# 2026-12-26: versions that share most words with ours but are another product: "Cloud Intense" on the
# Cloud page, a glitter topper on the mascara page, SPF 100 on the SPF 60 page.
VARIANT = re.compile(r"\b(intense|topper|waterproof|dewy|duo|trio|cream-to-foam|sa|jumbo|glaze|resurfacing|rich cream|(?<!\+ )set|"
                     r"reve|glamour|black orchid|pretty peony|absolu|coco mademoiselle|daisy dream|eilish no ?2|eczema relief moisturizing cream)\b", re.I)
# Tools that are normally sold as a set, so "6 piece set" in the title is still our product.
SET_ITEM = re.compile(r"\b(kit|pack|rollers?|brush(es)?|scrunchies?|razors?|duo|highlighter grip)\b", re.I)
SPF = re.compile(r"\bspf\s*(\d+)", re.I)
SCENT = re.compile(r"\bcheirosa\s*(\d+)", re.I)  # Sol de Janeiro mists are told apart by number only


# 2026-12-27: eBay sellers write packs in many other ways: "LOT (10) Gillette...", "3 Carmex...", "(6) Dove...",
# "THREE PACK", "Pack 4", "24 BULK", "4 Bottles", "3 of Jergens...". These passed odd_item, so $40 for ten cans
# was compared with Walmart's $3 can. eBay only: Walmart titles name the pack the same way ours do.
_NUM = {"two": 2, "twin": 2, "double": 2, "three": 3, "triple": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "ten": 10, "twelve": 12}
_PACK = re.compile(r"\b(?P<w>" + "|".join(_NUM) + r")[\s-]?packs?\b|packs?\s*(?:of\s*)?\(?(?P<a>\d{1,3})\b(?!\s*(?:fl|oz|ml|g)\b)|"
                   r"(?<![\d.])(?P<b>\d{1,3})[\s-]*(?:(?:bar|bottle|tube|can|stick)\s+)?(?:packs?|pac|pks?|bottles|cans|sticks|tubes|jars|bars|pieces|pcs?|pairs|units)\b|"
                   r"(?<![\d.])(?P<c>\d{1,2})\s?[x×](?=\s)", re.I)
_LOT = re.compile(r"\blots?\b|\bbulk\b|\bmulti-?\s?pack\b", re.I)


def pack_sizes(s):
    out = set()
    for m in _PACK.finditer(s or ""):
        g = m.groupdict()
        n = _NUM[g["w"].lower()] if g["w"] else int(g["a"] or g["b"] or g["c"])
        if n > 1:
            out.add(n)
    return out


def multi_pack(brand, name, title):
    """True when an eBay title sells several of our product (or another pack size than ours)."""
    title = (title or "").strip()
    if _LOT.search(title) and not _LOT.search(name or ""):
        return True
    ours = pack_sizes(name) | {int(n) for n in re.findall(r"\b(\d{1,3})[\s-]*(?:count|ct|pack|piece)", name or "", re.I)}
    theirs = pack_sizes(title)
    first = (words(brand) or [""])[0]
    m = re.match(r"\(?(\d{1,2})\s*([)~x×-]|of\b)?\s*(?!in\b)([^\d\W].*)", title, re.I)  # "3 Carmex...", "(6) Dove...", "3 New Megababe..."
    if m and int(m.group(1)) > 1 and ((m.group(2) or "") in (")", "~") or first in words(" ".join(m.group(3).split()[:3]))[:2]):
        theirs.add(int(m.group(1)))
    m = re.search(r"\(([2-9])\)$", title)  # "Cetaphil Gentle Foaming Cleanser 8oz (2)"
    if m:
        theirs.add(int(m.group(1)))
    return bool(theirs and not (theirs & ours))


def other_size(name, title):
    a, b = sizes(name), sizes(title)
    return bool(a and b and not (a & b))


def wrong_version(name, title):
    """True when a listing we matched is an odd item, another version or another SPF."""
    if odd_item(name, title):
        return True
    name, title = ((s or "").lower().replace("ê", "e").replace("no.", "no") for s in (name, title))
    mine = set(VARIANT.findall(name))
    if SET_ITEM.search(name):
        mine.add("set")
    if any(m not in mine for m in VARIANT.findall(title)):
        return True
    for number in (SPF, SCENT):
        a, b = set(number.findall(name)), set(number.findall(title))
        if a and b and not (a & b):
            return True
    return False


def wrong_match(name, title):
    """wrong_version, or the same product in another size: its price must not be compared."""
    return wrong_version(name, title) or other_size(name, title)


# --- UK stores (2026-12-26) ---------------------------------------------------------------------------------
# UK feeds spell and size things differently ("Moisturising Cream (454g)" is our "Moisturizing Cream 16 oz").
UK_SPELLING = [(re.compile(a, re.I), b) for a, b in (
    (r"isturis", "isturiz"), (r"ageing", "aging"), (r"colour", "color"), (r"volumis", "volumiz"),
    (r"energis", "energiz"), (r"stabilis", "stabiliz"), (r"moisturizer s\b", "moisturizers"), (r"\bcrème\b", "creme"))]
# Words a store adds to a title without it being another product.
FILLER = set("""skin hair types type all dry very normal oily sensitive combination women men unisex face facial body daily
fragrance free paraben cruelty vegan fluid ounce each bottle jar tube spray unscented adults adult dermatologist recommended
prone your our is it size full everyday color treated""".split())
_KEY = str.maketrans("éèêëôöüûàâçñíì", "eeeeoouuaacnii")


def brand_key(b):
    return re.sub(r"[^a-z0-9]", "", (b or "").lower().translate(_KEY))


def american(s):
    s = (s or "").translate(_KEY)
    for rx, to in UK_SPELLING:
        s = rx.sub(to, s)
    return s


def volume(s):
    """All sizes in the text as ml or g numbers (1 g counted as 1 ml), or an empty list."""
    out = []
    for n, u in SIZE.findall(s or ""):
        v = float(n.replace(",", ".")); u = re.sub(r"[\s.]", "", u.lower())
        if u in ("oz", "floz"):
            out += [v * 28.35, v * 29.57]
        elif u in ("ml", "g", "gr"):
            out.append(v)
        elif u == "l":
            out.append(v * 1000)
    return out


def same_size(a, b, tol=0.03):
    """True/False when both texts have a size, None when one of them has none."""
    a, b = volume(a), volume(b)
    if not a or not b:
        return None
    return any(abs(x - y) <= tol * max(x, y) for x in a for y in b)


def surely_same(brand, name, title):
    """Strict match for feeds that nobody checks by hand: every word of our name is in the title, the title adds
    only filler words, and both show the same size."""
    name, title = american(name), american(title)
    if not same_size(name, title) or wrong_version(name, title) or odd_item(title, name):
        return False
    if score(brand, SIZE.sub(" ", name), SIZE.sub(" ", title)) < 1:
        return False
    ours = set(words(brand)) | set(words(SIZE.sub(" ", name)))
    return all(w in ours or w in FILLER or w + "s" in ours or w.rstrip("s") in ours for w in words(SIZE.sub(" ", title)))
