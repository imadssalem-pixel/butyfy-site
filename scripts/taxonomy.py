"""Subcategories for the category menu, worked out from product names (first matching rule wins)."""
import re

SUBS = {
    "skin": [("Sunscreen", r"\bspf\b|sunscreen|sun serum|\bsun\b|uv "), ("Eye care", r"\beye"), ("Lip care", r"\blip"),
             ("Masks & patches", r"mask|patch|pads?\b|strips"), ("Cleansers", r"cleans|wash|micellar|scrub|cold cream|foaming|makeup remov|microfoliant|towelettes"),
             ("Toners & mists", r"toner|mist|water\b|witch hazel|spray|essence\b(?!.*serum)"),
             ("Serums & treatments", r"serum|ampoule|booster|treatment|solution|retin|acid|peel|drops|essence|lotion\b(?=.*drying)|gel 0|concentrate|oil\b|ferulic"),
             ("Moisturizers", r"cream|moistur|lotion|hydrator|gel|balm|baume|jelly|ointment")],
    "makeup": [("Brows", r"brow"), ("Eyes", r"mascara|liner|eyeshadow|shadow|palette|lash|eye pencil|kohl"),
               ("Lips", r"\blip|gloss|lipstick|lipcolor|lip kit|almost lipstick"),
               ("Cheeks", r"blush|bronz|highlight|luminiz|contour|glow\b|killawatt|light wand|ambient|tint stick|sculpt|flush|cloud paint"),
               ("Tools", r"sponge|brush|blender"), ("Face", r".")],
    "hair": [("Hair tools", r"dryer|iron|styler|straightener|airwrap|flexstyle|volumizer|brush|corrale|curl id"),
             ("Dry shampoo", r"dry shampoo|dryspun|detox dry"), ("Shampoo", r"shampoo|\bbain\b|cleansing conditioner|co-?wash"),
             ("Conditioner", r"conditioner"), ("Scalp & growth", r"scalp|minoxidil|supplement|growth|nutrafol|rogaine"),
             ("Accessories", r"pillowcase|hair ties|skinnies"),
             ("Masks & treatments", r"mask|treatment|perfector|repair|bond|serum|oil|elixir|protector|ciment|reconstruct"),
             ("Styling", r".")],
    "frag": [("Body mists", r"\bmist\b"),
             ("Men", r"homme|\bmen\b|\bman\b|for men|sauvage|bleu de|eros|invictus|1 million|phantom|le male|le beau(?! le parfum)|bad boy|spicebomb|luna rossa|\buomo\b|polo|boss|most wanted|explorer|legend|a\*men|gentleman|acqua di gi|\bcode\b|dylan blue|fahrenheit|aventus|silver mountain|club de nuit|layton|nautica|cool water|\by eau|l'homme|the one eau de parfum for men|212 vip black|hero eau|stronger with you|le beau le parfum"),
             ("Unisex", r"lost cherry|tobacco vanille|oud wood|ombr|fabulous|replica|baccarat|santal|another 13|mojave|gypsy|jo malone|wood sage|english pear|peony|missing person|not a perfume|ck one|khamrah|vanilla 28|black orchid"),
             ("Women", r".")],
    "body": [("Oral care", r"tooth|floss|mouthwash|whitestrips|whitening|sonicare|oral-b|listerine|crest|colgate"),
             ("Sun & tan", r"\bspf\b|sunscreen|tan|bronzing|self-tan|uv clear"),
             ("Shaving & hair removal", r"razor|shave|hair remov|ingrown|venus|schick|veet|nair|flamingo|billie"),
             ("Deodorant", r"deodorant|antiperspirant"), ("Lip care", r"\blip|chapstick|carmex|beeswax"),
             ("Scrubs", r"scrub|exfoliat|kp bump"), ("Fragrance mists", r"\bmist\b"),
             ("Hand & foot", r"\bhand|foot|hands"),
             ("Body wash & soap", r"wash|soap|shower|cleanser|bar\b|castile"),
             ("Body oils", r"\boil\b"), ("Lotions & creams", r".")],
    "acc": [("Hair accessories", r"scrunch|claw|clip|hair tie|elastic|headband|bobby|hair ring|sprunchie|teleties|turban|towel wrap|hair towel|pillowcase|rollers|heatless|sleep mask|spiral"),
            ("Nail care", r"nail|cuticle|manicure|lacquer|polish|top coat|base coat|press-on|clipper|nipper|pumi|gel|mani"),
            ("Lashes & brows", r"lash|brow|tweezer|eyebrow"),
            ("Mirrors", r"mirror"),
            ("Brushes & sponges", r"brush|sponge|blender"),
            ("Skincare tools", r"gua sha|roller|device|wand|dermaplan|razor|patch|towels|pads|killa|micropoint"),
            ("Makeup bags & cases", r"bag|case|pouch|weekender"),
            ("Travel kits", r"travel|bottle|capsule|gotoob|flatpak|mini|set"),
            ("Hair accessories", r".")],
}


def sub_for(p):
    text = f'{p["name"]} {p["brand"]}'.lower()
    for label, rx in SUBS.get(p["cat"], []):
        if re.search(rx, text):
            return label
    return "Other"


DISPLAY = {
    "skin": ["Cleansers", "Toners & mists", "Serums & treatments", "Moisturizers", "Sunscreen", "Eye care", "Masks & patches", "Lip care", "Other"],
    "makeup": ["Face", "Eyes", "Brows", "Lips", "Cheeks", "Tools"],
    "hair": ["Shampoo", "Conditioner", "Masks & treatments", "Styling", "Dry shampoo", "Scalp & growth", "Hair tools", "Accessories"],
    "frag": ["Women", "Men", "Unisex", "Body mists"],
    "acc": ["Hair accessories", "Makeup bags & cases", "Brushes & sponges", "Nail care", "Lashes & brows", "Mirrors", "Skincare tools", "Travel kits"],
    "body": ["Lotions & creams", "Body wash & soap", "Scrubs", "Body oils", "Deodorant", "Sun & tan", "Shaving & hair removal", "Hand & foot", "Lip care", "Oral care", "Fragrance mists"],
}


def sub_order():
    return DISPLAY
