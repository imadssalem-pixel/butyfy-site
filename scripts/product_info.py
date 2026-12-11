"""Product details for the product pages: what it is, size, key ingredients, who it's made for,
how products of this type are usually used, and a short FAQ.

Only from data we are allowed to use:
  * the product name and brand (what the brand itself calls it: "for dry skin", "SPF 50"),
  * our own category and type (scripts/taxonomy.py),
  * the size parsed by scripts/smart_prices.py,
  * the ingredient list from Open Beauty Facts (data/obf-details.json, ODbL, credited on the page).
Nothing is copied from store pages. Ingredient notes and usage tips are our own general text
about the ingredient or product type, worded as "commonly used for", never as a claim about
what this product does. Store feed descriptions are not copied (see scripts/awin_feeds.py).
"""
import re
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dupes import ACTIVES, ACT_OF

# Short, general notes on well-known ingredients (our own wording). Keys match dupes.ACTIVES groups.
NOTES = {
    "niacinamide": "a form of vitamin B3, commonly used for uneven tone, visible pores and the skin barrier",
    "vitamin c": "an antioxidant, commonly used for dullness and uneven tone",
    "retinol": "a vitamin A ingredient, commonly used for fine lines and texture; usually used at night with sunscreen by day",
    "retinal": "a vitamin A ingredient closely related to retinol, usually used at night",
    "retinyl": "a gentler vitamin A ester, often found in beginner retinoid products",
    "bakuchiol": "a plant-based ingredient often chosen as a gentler alternative to retinol",
    "hyaluronic acid": "a humectant that draws water into the skin's surface for hydration",
    "salicylic acid": "a BHA that works inside pores, commonly used for blackheads and breakouts",
    "glycolic acid": "an AHA exfoliant, commonly used for dullness and rough texture",
    "mandelic acid": "a larger-molecule AHA, often picked as a gentler exfoliant",
    "azelaic acid": "commonly used for redness, uneven tone and breakouts",
    "benzoyl peroxide": "a well-known acne-fighting ingredient; can bleach fabrics",
    "ceramides": "lipids that are a natural part of the skin barrier, used to help keep moisture in",
    "peptides": "short chains of amino acids, popular in firming and anti-aging formulas",
    "centella": "centella asiatica (cica), popular in soothing formulas",
    "snail mucin": "snail secretion filtrate, popular in K-beauty for hydration",
    "zinc oxide": "a mineral UV filter",
    "avobenzone": "a chemical UVA filter",
    "squalane": "a lightweight, skin-friendly emollient oil",
    "panthenol": "pro-vitamin B5, used for hydration and soothing",
    "allantoin": "a soothing, skin-conditioning ingredient",
    "urea": "a humectant that also softens rough, dry skin",
    "tranexamic acid": "commonly used for dark spots and uneven tone",
    "alpha arbutin": "commonly used for dark spots and uneven tone",
    "caffeine": "often used in eye creams for puffiness and in hair products for the scalp",
    "zinc pca": "often used in products for oily skin and scalps",
    "ketoconazole": "an anti-dandruff (antifungal) ingredient",
    "pyrithione zinc": "a classic anti-dandruff ingredient",
    "argan oil": "a nourishing plant oil used for dry skin and hair",
    "shea butter": "a rich plant butter used to soften and protect dry skin and hair",
    "minoxidil": "an FDA-approved ingredient for hair regrowth; read the label before use",
    "biotin": "a B vitamin that is popular in hair products",
    "rosemary oil": "a plant oil popular in scalp and hair-growth routines",
}
NOTES["lactic acid (AHA)"] = "a gentle AHA exfoliant that also hydrates"
ACT_OF = dict(ACT_OF, **{"lactic acid": "lactic acid (AHA)"})

# Who the brand says it's for, from words in the product name (EN/FR/ES/DE/IT/NL).
NEEDS = [
    ("dry skin", r"dry skin|peau(x)? s[eè]che|piel seca|trockene haut|pelle secca|droge huid|for dry|very dry|extra dry"),
    ("oily skin", r"oily|peau(x)? grasse|piel grasa|fettige haut|pelle grassa|vette huid|oil[- ]control|mattif"),
    ("combination skin", r"combination|peau(x)? mixte|piel mixta|mischhaut"),
    ("sensitive skin", r"sensitive|sensible|sensibles|empfindlich|sensibile|gevoelige"),
    ("acne-prone skin", r"acne|blemish|breakout|imperfection|unreinheit|spot treatment|pimple|clear skin"),
    ("mature skin", r"anti[- ]?(age|aging|ageing|wrinkle|rides|falten|arrugas)|wrinkle|firming|lifting|mature"),
    ("dull or uneven tone", r"dark spot|brightening|anti[- ]?tache|pigment|even tone|radiance|illuminat"),
    ("dry or damaged hair", r"damaged|repair|dry hair|cheveux secs|cabello seco|trockenes haar|broken|bond"),
    ("curly hair", r"curl|boucl|rizos|locken|coils?\b"),
    ("frizzy hair", r"frizz"),
    ("fine or thin hair", r"fine hair|volum|thin|thickening|cheveux fins|feines haar"),
    ("color-treated hair", r"colou?r(ed|[- ]?treated|[- ]?safe|[- ]?protect)|cheveux colorés|coloriert"),
    ("dandruff", r"dandruff|anti[- ]?pellicul|anticaspa|schuppen|forfora|head ?& ?shoulders"),
    ("oily scalp or hair", r"oily (hair|scalp)|cheveux gras|cabello graso|fettiges haar"),
    ("babies and kids", r"\bbaby\b|\bbébé\b|\bbebe\b|\bkids?\b|enfants?|niños|kinder|bambini"),
    ("men", r"\bmen\b|\bmen's\b|homme|hombre|herren|\bfor him\b|beard"),
]
NEEDS_RE = [(k, re.compile(rx, re.I)) for k, rx in NEEDS]
SPF_RE = re.compile(r"\bspf\s*(\d{2,3})\b|\bfps\s*(\d{2,3})\b|\blsf\s*(\d{2,3})\b", re.I)

TYPE_NAMES = {  # singular noun for the type, used in sentences
    ("skin", "Cleansers"): "face cleanser", ("skin", "Toners & mists"): "toner or face mist", ("skin", "Serums & treatments"): "serum or treatment",
    ("skin", "Moisturizers"): "moisturizer", ("skin", "Sunscreen"): "sunscreen", ("skin", "Eye care"): "eye-care product",
    ("skin", "Masks & patches"): "face mask or patch", ("skin", "Lip care"): "lip-care product",
    ("makeup", "Face"): "face makeup product", ("makeup", "Eyes"): "eye makeup product", ("makeup", "Brows"): "brow product",
    ("makeup", "Lips"): "lip makeup product", ("makeup", "Cheeks"): "cheek product", ("makeup", "Tools"): "makeup tool",
    ("hair", "Shampoo"): "shampoo", ("hair", "Conditioner"): "conditioner", ("hair", "Masks & treatments"): "hair mask or treatment",
    ("hair", "Styling"): "hair styling product", ("hair", "Dry shampoo"): "dry shampoo", ("hair", "Scalp & growth"): "scalp or hair-growth product",
    ("hair", "Hair tools"): "hair tool", ("frag", "Women"): "fragrance", ("frag", "Men"): "fragrance", ("frag", "Unisex"): "unisex fragrance",
    ("frag", "Body mists"): "body mist", ("body", "Lotions & creams"): "body lotion or cream", ("body", "Body wash & soap"): "body wash or soap",
    ("body", "Scrubs"): "body scrub", ("body", "Body oils"): "body oil", ("body", "Deodorant"): "deodorant", ("body", "Sun & tan"): "sun or tanning product",
    ("body", "Shaving & hair removal"): "shaving or hair-removal product", ("body", "Hand & foot"): "hand or foot product",
    ("body", "Lip care"): "lip balm", ("body", "Oral care"): "oral-care product", ("body", "Fragrance mists"): "fragrance mist",
}

# General usage tips per type (our own text). Always followed by "follow the directions on the pack".
HOW = {
    ("skin", "Cleansers"): ["Wet your face with lukewarm water.", "Massage a small amount over the skin for 30 to 60 seconds.", "Rinse well and pat dry. Use morning and/or evening."],
    ("skin", "Toners & mists"): ["Use after cleansing, on clean skin.", "Pat in with your hands or a cotton pad, or mist over the face.", "Follow with serum and moisturizer."],
    ("skin", "Serums & treatments"): ["Apply a few drops to clean, dry skin, before moisturizer.", "Start every other day if it contains acids or retinoids, then build up.", "Wear sunscreen during the day, especially with exfoliating acids or vitamin A."],
    ("skin", "Moisturizers"): ["Apply after cleansing and serums, morning and/or night.", "Use a pea- to almond-sized amount for the face and neck.", "In the morning, follow with sunscreen unless it already has SPF."],
    ("skin", "Sunscreen"): ["Apply as the last step of your morning routine, 15 minutes before sun.", "Use about a quarter teaspoon (1.25 ml) for the face, or two finger lengths.", "Reapply every 2 hours outdoors and after swimming, sweating or towel drying."],
    ("skin", "Eye care"): ["Tap a rice-grain amount around the eye bone with your ring finger.", "Avoid getting it into the eyes.", "Use morning and/or night."],
    ("skin", "Masks & patches"): ["Use on clean skin.", "Leave on for the time on the pack, usually 10 to 20 minutes.", "Most masks are used 1 to 3 times a week."],
    ("skin", "Lip care"): ["Apply to lips as often as needed.", "At night, use a thicker layer as an overnight treatment."],
    ("makeup", "Face"): ["Start with moisturized skin (and sunscreen by day).", "Apply in thin layers with fingers, a sponge or a brush, and build up where needed.", "Remove fully at night before skincare."],
    ("makeup", "Eyes"): ["Apply to clean, dry lids or lashes.", "Build in thin layers to avoid clumps or creasing.", "Replace mascara and liquid liners about every 3 months."],
    ("makeup", "Brows"): ["Brush brows up first.", "Fill sparse areas with light, hair-like strokes.", "Set with a brow gel if needed."],
    ("makeup", "Lips"): ["Start with smooth, moisturized lips.", "Line first for sharper edges, then fill in.", "Blot and reapply for longer wear."],
    ("makeup", "Cheeks"): ["Apply after foundation or skin tint.", "Start with a little product and blend outwards.", "Build up slowly for a natural look."],
    ("hair", "Shampoo"): ["Wet hair well.", "Massage a small amount into the scalp, then rinse; the lengths get cleaned as it rinses through.", "Follow with conditioner."],
    ("hair", "Conditioner"): ["After shampoo, squeeze out excess water.", "Apply from mid-lengths to ends, avoiding the roots if your hair gets oily.", "Leave 1 to 3 minutes, then rinse."],
    ("hair", "Masks & treatments"): ["Apply to clean, towel-dried hair, mostly mid-lengths to ends.", "Leave on for the time on the pack.", "Rinse (unless it's a leave-in). Most are used once or twice a week."],
    ("hair", "Styling"): ["Start with a small amount on damp or dry hair, as the pack says.", "Spread evenly with fingers or a comb.", "Style as usual; add more only if needed."],
    ("hair", "Dry shampoo"): ["Shake well and spray at the roots from about 20 cm away.", "Wait a minute, then massage in and brush through."],
    ("hair", "Scalp & growth"): ["Use consistently as the label says; results on hair growth usually take months.", "Check the label for warnings and talk to a doctor if hair loss is sudden."],
    ("frag", "Women"): ["Spray on pulse points: wrists, neck and behind the ears.", "Apply on moisturized skin to make it last longer.", "Don't rub wrists together."],
    ("frag", "Men"): ["Spray on the neck and chest, 1 to 3 sprays.", "Apply on moisturized skin to make it last longer."],
    ("frag", "Unisex"): ["Spray on pulse points: wrists, neck and behind the ears.", "Apply on moisturized skin to make it last longer."],
    ("frag", "Body mists"): ["Mist over the body and hair after showering.", "Reapply during the day; body mists are lighter than perfume."],
    ("body", "Lotions & creams"): ["Apply to slightly damp skin after showering to lock in moisture.", "Massage in until absorbed, focusing on dry areas."],
    ("body", "Body wash & soap"): ["Lather on wet skin with hands or a sponge.", "Rinse well; follow with a body lotion if your skin feels dry."],
    ("body", "Scrubs"): ["Massage over wet skin in circles.", "Rinse well. Most scrubs are used 1 to 3 times a week, not on broken skin."],
    ("body", "Body oils"): ["Apply to damp skin after showering.", "A few drops go a long way; massage in."],
    ("body", "Deodorant"): ["Apply to clean, dry underarms.", "Antiperspirants work best applied at night."],
    ("body", "Sun & tan"): ["Sunscreen: apply generously 15 minutes before sun and reapply every 2 hours.", "Self-tan: exfoliate first, apply evenly and wash hands after."],
    ("body", "Hand & foot"): ["Apply to clean skin and massage in.", "For very dry feet or hands, apply at night and wear cotton socks or gloves."],
    ("body", "Lip care"): ["Apply as often as needed, especially outdoors and before bed."],
    ("body", "Oral care"): ["Brush twice a day for two minutes.", "Follow the age directions on the pack for children's products."],
}


def pretty_ing(x):
    return re.sub(r"\b([a-z])", lambda m: m.group(1).upper(), x) if len(x) > 3 else x.upper()


def needs_of(p):
    text = p["name"]
    out = [k for k, rx in NEEDS_RE if rx.search(text)]
    if p.get("cat") not in ("skin", "body") or p.get("sub") in ("Oral care",):
        out = [k for k in out if "skin" not in k and k != "dull or uneven tone"]
    if p.get("cat") != "hair":
        out = [k for k in out if "hair" not in k and k not in ("dandruff", "oily scalp or hair")]
    return out


def spf_of(p):
    m = SPF_RE.search(p["name"])
    return next((g for g in m.groups() if g), None) if m else None


def info(p, det):
    """Everything the page needs, from allowed data only."""
    d = det.get(p["id"]) or {}
    ings = d.get("i") or []
    actives = []
    for i in ings:
        g = ACT_OF.get(i)
        if g and g not in actives:
            actives.append(g)
    fragrance = any(i in ("fragrance", "parfum", "parfum fragrance", "perfume", "aroma") for i in ings)
    return {
        "type": TYPE_NAMES.get((p["cat"], p.get("sub")), {"skin": "skincare product", "makeup": "makeup product", "hair": "hair-care product",
                                                            "frag": "fragrance", "body": "body-care product", "acc": "beauty accessory"}.get(p["cat"], "beauty product")),
        "needs": needs_of(p), "spf": spf_of(p), "actives": actives, "ings": ings, "fragrance": fragrance if ings else None,
        "how": HOW.get((p["cat"], p.get("sub"))),
    }


def size_text(size):
    """{"v": 473, "u": "ml"} -> '16 fl oz (473 ml)'."""
    if not size:
        return ""
    v, u = size["v"], size["u"]
    if u == "ml":
        oz = v / 29.5735
        return f"{oz:.1f} fl oz ({round(v)} ml)".replace(".0 fl", " fl")
    oz = v / 28.3495
    return f"{oz:.1f} oz ({round(v)} g)".replace(".0 oz", " oz")


def a_an(w):
    w = w.lower()
    return "an" if (w[:1] in "aeio" or w.startswith(("8", "11 ", "11.", "18 ", "18."))) else "a"


def about(p, inf, size, cat_name):
    """Two or three plain sentences built from facts we have."""
    s = [f'{p["name"]} is {a_an(inf["type"])} {inf["type"]} from {p["brand"]}' + (f', in {a_an(size)} {size} size' if size else "") + "."]
    if inf["spf"]:
        s.append(f'Its name lists SPF {inf["spf"]} sun protection.')
    if inf["needs"]:
        s.append(f'{p["brand"]} names it for {", ".join(inf["needs"][:-1]) + " and " + inf["needs"][-1] if len(inf["needs"]) > 1 else inf["needs"][0]}.')
    if inf["actives"]:
        a = inf["actives"][:4]
        s.append(f'Its ingredient list includes {", ".join(a[:-1]) + " and " + a[-1] if len(a) > 1 else a[0]}.')
    s.append(f"Butyfy lists it under {cat_name} › {p.get('sub') or 'Other'} and compares its price across online stores, so you can see the lowest price before you buy.")
    return " ".join(s)
