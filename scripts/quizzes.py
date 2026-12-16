"""Hair and body routine quizzes (Emad 2026-12-16: "also make it for hair and body"), same style as the skincare quiz.

  /routine-hair.html, /routine-body.html  (+ /fr/ /es/ /de/ versions)
  /data/routine-hair.json, /data/routine-body.json   (products, shared by all languages)
  static/quiz.js                                     (scoring + results, strings come from the page)

Built from scripts/build_extras.py (build(x) gets that module, for page(), english(), price_map() and friends).
Product names stay in English, like the product pages. Celixi (Emad's brand) is shown in the middle of each
step's picks, between two competitors, with a Featured label. No medical claims: picks come from product
names, published ingredient lists and today's prices.
"""
import json, re, hashlib

LANGS = ["en", "fr", "es", "de"]

# ---- which products go in each step, and the tags read from the name / ingredient list ----
HAIR_STEPS = [
    ("shampoo", {"Shampoo"}, None, r"\b(dye|coloration|perm)\b"),
    ("conditioner", {"Conditioner"}, None, r"\b(dye|coloration|perm|shampoo|shampoing|champ[uú])\b"),
    ("treatment", {"Masks & treatments", "Scalp & growth"}, None, r"\b(dye|coloration|perm|spray wax|hairspray)\b"),
    ("finish", {"Styling", "Masks & treatments"}, r"leave[- ]?in|oil|serum|cream|cr[eè]me|spray|mist|milk|primer|protect|curl|smooth|frizz|gel|mousse|balm|elixir|lotion",
     r"\b(dye|coloration|colou?ration|perm|shampoo|shampoing|champ[uú]|wash|dusche|hairspray|spiking|glue|wax|clay|pomade|mask|masque|maske)\b|permanent|hair food|ballsack"),
]
HAIR_TAGS = {
    "repair": r"repair|bond|damage|plex|keratin|reconstruct|strength|break|olaplex|k18|bonding|rescue|restor",
    "frizz": r"frizz|smooth|sleek|humidity|tame|anti-frizz|silk|shine|gloss",
    "curl": r"curl|coil|wave|wavy|defin|natural hair|ringlet|bounce",
    "volume": r"volum|thick|full|lift|root|biotin|rosemary|densi|plump|body\b",
    "oily": r"clarif|purif|oil control|balanc|detox|cleansing|charcoal|tea tree|greasy|fresh|scalp scrub|exfoliat",
    "dry": r"moistur|hydrat|nourish|\bdry\b|butter|coconut|argan|shea|avocado|honey|replenish|intense|rich",
    "dandruff": r"dandruff|ketoconazole|pyrithione|flak|\bitch|nizoral|selsun|t/gel|head & shoulders|anticaspa|antipelliculaire|antischuppen|scalp care|scalp relief",
    "color": r"colou?r|blonde|purple|brass|vibrant|fade|silver|toning|tone",
    "gentle": r"sulfate[- ]free|sulphate[- ]free|gentle|sensitive|fragrance[- ]free|baby|mild",
    "heat": r"heat|thermal|blow ?dry|thermique|hitzeschutz",
}
HAIR_ACTIVES = {"ketoconazole": "dandruff", "pyrithione zinc": "dandruff", "salicylic acid": "oily", "biotin": "volume", "rosemary oil": "volume",
                "caffeine": "volume", "argan oil": "dry", "shea butter": "dry", "panthenol": "repair", "peptides": "repair"}

BODY_STEPS = [
    ("wash", {"Body wash & soap"}, None, r"\b(shampoo|hair|lotion|face|facial|visage)\b|body butter|body cream|blemish"),
    ("moisturize", {"Lotions & creams", "Body oils"}, None, r"\b(face|visage|gesicht|facial|eye|hand|foot|feet|lip|tattoo|nipple|diaper|nappy)\b"),
    ("deodorant", {"Deodorant"}, None, None),
    ("sun", {"Sun & tan", "Sunscreen"}, r"spf|sunscreen|sun ?screen|sun lotion|sun spray|uv|protect|solaire|sonnen|solar", r"self[- ]?tan|tanning|bronz|after[- ]?sun|apr[eè]s|tan\b"),
    ("extra", {"Scrubs", "Hand & foot", "Lip care"}, None, r"\b(lipstick|gloss)\b"),
]
BODY_TAGS = {
    "dry": r"dry skin|very dry|hydrat|moistur|nourish|butter|shea|cocoa|intensive|ceramide|urea|eczema|replenish",
    "rough": r"rough|bump|smooth|exfoliat|scrub|urea|lactic|salicylic|glycolic|\baha\b|\bbha\b|polish|renew|resurfac",
    "sensitive": r"sensitive|fragrance[- ]free|unscented|gentle|oat|colloidal|baby|hypoallergenic|calm|sooth|eczema|cerave|vanicream|aveeno|cetaphil|eucerin|mild",
    "glow": r"glow|radian|bright|even|vitamin c|niacinamide|shimmer|luminous|illumin",
    "fresh": r"fresh|odou?r|48 ?h|72 ?h|clinical|antiperspirant|sport|active|cool|all day|protection",
    "breakouts": r"acne|blemish|salicylic|benzoyl|clarif|tea tree|charcoal|purif",
    "natural": r"aluminium[- ]free|aluminum[- ]free|natural|0% alu",
}
BODY_ACTIVES = {"urea": "rough", "salicylic acid": "rough", "glycolic acid": "rough", "ceramides": "dry", "shea butter": "dry", "squalane": "dry",
                "niacinamide": "glow", "vitamin c": "glow", "benzoyl peroxide": "breakouts", "panthenol": "sensitive"}

# Tags that make sense for a step (others are dropped, e.g. "dry skin" on a deodorant because it contains shea butter)
STEP_TAGS = {"deodorant": {"fresh", "natural", "sensitive"}, "sun": {"sensitive", "dry", "glow"}}

# ---- scoring settings passed to static/quiz.js ----
SCORE = {
    "hair": {
        "type": {"straight": [], "wavy": ["curl", "frizz"], "curly": ["curl", "dry"], "coily": ["curl", "dry"], "fine": ["volume"]},
        "avoid": {"fine": ["dry"], "straight": ["curl"]},
        "goal": {"damage": ["repair", "heat"], "frizz": ["frizz", "heat"], "dry": ["dry"], "dandruff": ["dandruff"], "oily": ["oily"],
                 "volume": ["volume"], "color": ["color", "gentle"]},
        "weight": {"shampoo": 3, "conditioner": 2, "treatment": 3, "finish": 2},
    },
    "body": {
        "type": {"dry": ["dry"], "rough": ["rough", "dry"], "normal": [], "sensitive": ["sensitive"], "oily": ["breakouts"]},
        "avoid": {"sensitive": ["rough"]},
        "goal": {"soft": ["dry"], "smooth": ["rough"], "glow": ["glow"], "calm": ["sensitive"], "fresh": ["fresh", "natural"], "breakouts": ["breakouts"]},
        "weight": {"wash": 2, "moisturize": 3, "deodorant": 2, "sun": 1, "extra": 3},
    },
}

# ---- words, per language ----
T = {
"hair": {
 "en": {"title": "Find my hair routine: free hair quiz with the best prices | Butyfy",
        "desc": "Answer 3 questions and get a shampoo, conditioner, treatment and leave-in that suit your hair type, concern and budget, at the best price.",
        "h1": "Find my hair routine", "crumb": "Hair routine quiz",
        "sub": "Answer 3 quick questions. We pick a shampoo, conditioner, treatment and leave-in that fit your hair and budget, at the best price we can find in your country.",
        "q": [("type", "1. What is your hair like?", [("straight", "Straight"), ("wavy", "Wavy"), ("curly", "Curly"), ("coily", "Coily or tightly curled"), ("fine", "Fine or thin")]),
              ("goal", "2. What would you most like to improve?", [("damage", "Damage and breakage"), ("frizz", "Frizz"), ("dry", "Dryness"), ("dandruff", "Flakes and itchy scalp"),
                                                                    ("oily", "Oily roots"), ("volume", "Flat hair, more volume"), ("color", "Keep my colour fresh")])],
        "steps": {"shampoo": "Shampoo", "conditioner": "Conditioner", "treatment": "Mask or treatment", "finish": "Leave-in and styling"},
        "why": {"repair": "made for damaged hair", "frizz": "for frizz and smoothness", "curl": "for curls and waves", "volume": "for volume", "oily": "for oily roots",
                "dry": "for dry hair", "dandruff": "anti-dandruff", "color": "for coloured hair", "gentle": "gentle formula", "heat": "heat protection"},
        "note": "Picks are based on product names, published ingredient lists and today&rsquo;s prices, not medical advice. Check the label if you have allergies, and see a doctor or dermatologist about hair loss or scalp problems.",
        "btn": "Show my hair routine"},
 "fr": {"title": "Ma routine cheveux : quiz gratuit avec les meilleurs prix | Butyfy",
        "desc": "Répondez à 3 questions et recevez un shampooing, un après-shampooing, un soin et un sans-rinçage adaptés à vos cheveux et à votre budget, au meilleur prix.",
        "h1": "Ma routine cheveux idéale", "crumb": "Quiz routine cheveux",
        "sub": "Répondez à 3 questions rapides. Nous choisissons un shampooing, un après-shampooing, un soin et un sans-rinçage adaptés à vos cheveux et à votre budget, au meilleur prix trouvé dans votre pays.",
        "q": [("type", "1. Comment sont vos cheveux ?", [("straight", "Raides"), ("wavy", "Ondulés"), ("curly", "Bouclés"), ("coily", "Frisés ou crépus"), ("fine", "Fins")]),
              ("goal", "2. Que voulez-vous surtout améliorer ?", [("damage", "Cheveux abîmés et cassants"), ("frizz", "Frisottis"), ("dry", "Sécheresse"), ("dandruff", "Pellicules et cuir chevelu qui gratte"),
                                                                  ("oily", "Racines grasses"), ("volume", "Cheveux plats, plus de volume"), ("color", "Garder ma couleur éclatante")])],
        "steps": {"shampoo": "Shampooing", "conditioner": "Après-shampooing", "treatment": "Masque ou soin", "finish": "Sans-rinçage et coiffage"},
        "why": {"repair": "pour cheveux abîmés", "frizz": "anti-frisottis", "curl": "pour boucles et ondulations", "volume": "pour le volume", "oily": "pour racines grasses",
                "dry": "pour cheveux secs", "dandruff": "antipelliculaire", "color": "pour cheveux colorés", "gentle": "formule douce", "heat": "protection chaleur"},
        "note": "Sélection basée sur le nom des produits, les listes d&rsquo;ingrédients publiées et les prix du jour, pas un avis médical. Vérifiez l&rsquo;étiquette en cas d&rsquo;allergie et consultez un médecin ou un dermatologue pour une chute de cheveux ou un problème de cuir chevelu.",
        "btn": "Voir ma routine cheveux"},
 "es": {"title": "Mi rutina capilar: test gratis con los mejores precios | Butyfy",
        "desc": "Responde 3 preguntas y te recomendamos champú, acondicionador, tratamiento y producto sin aclarado para tu pelo y tu presupuesto, al mejor precio.",
        "h1": "Mi rutina capilar ideal", "crumb": "Test de rutina capilar",
        "sub": "Responde 3 preguntas rápidas. Elegimos champú, acondicionador, tratamiento y producto sin aclarado para tu pelo y tu presupuesto, al mejor precio que encontramos en tu país.",
        "q": [("type", "1. ¿Cómo es tu pelo?", [("straight", "Liso"), ("wavy", "Ondulado"), ("curly", "Rizado"), ("coily", "Muy rizado o afro"), ("fine", "Fino")]),
              ("goal", "2. ¿Qué te gustaría mejorar más?", [("damage", "Daño y rotura"), ("frizz", "Encrespamiento"), ("dry", "Sequedad"), ("dandruff", "Caspa y picor"),
                                                            ("oily", "Raíces grasas"), ("volume", "Pelo sin volumen"), ("color", "Mantener el color")])],
        "steps": {"shampoo": "Champú", "conditioner": "Acondicionador", "treatment": "Mascarilla o tratamiento", "finish": "Sin aclarado y peinado"},
        "why": {"repair": "para pelo dañado", "frizz": "antiencrespamiento", "curl": "para rizos y ondas", "volume": "para dar volumen", "oily": "para raíces grasas",
                "dry": "para pelo seco", "dandruff": "anticaspa", "color": "para pelo teñido", "gentle": "fórmula suave", "heat": "protección del calor"},
        "note": "Selección basada en el nombre de los productos, las listas de ingredientes publicadas y los precios de hoy, no es consejo médico. Revisa la etiqueta si tienes alergias y consulta a un médico o dermatólogo si tienes caída del pelo o problemas del cuero cabelludo.",
        "btn": "Ver mi rutina capilar"},
 "de": {"title": "Meine Haarpflege-Routine: kostenloser Haar-Test mit Bestpreisen | Butyfy",
        "desc": "Beantworten Sie 3 Fragen und erhalten Sie Shampoo, Spülung, Kur und Leave-in passend zu Haartyp, Wunsch und Budget, zum besten Preis.",
        "h1": "Meine ideale Haarpflege-Routine", "crumb": "Haarpflege-Test",
        "sub": "Beantworten Sie 3 kurze Fragen. Wir wählen Shampoo, Spülung, Kur und Leave-in passend zu Ihrem Haar und Budget, zum besten Preis, den wir in Ihrem Land finden.",
        "q": [("type", "1. Wie ist Ihr Haar?", [("straight", "Glatt"), ("wavy", "Wellig"), ("curly", "Lockig"), ("coily", "Kraus oder Afro"), ("fine", "Fein oder dünn")]),
              ("goal", "2. Was möchten Sie am meisten verbessern?", [("damage", "Schäden und Haarbruch"), ("frizz", "Frizz"), ("dry", "Trockenheit"), ("dandruff", "Schuppen und juckende Kopfhaut"),
                                                                     ("oily", "Fettiger Ansatz"), ("volume", "Plattes Haar, mehr Volumen"), ("color", "Farbe frisch halten")])],
        "steps": {"shampoo": "Shampoo", "conditioner": "Spülung", "treatment": "Maske oder Kur", "finish": "Leave-in und Styling"},
        "why": {"repair": "für strapaziertes Haar", "frizz": "gegen Frizz", "curl": "für Locken und Wellen", "volume": "für Volumen", "oily": "für fettigen Ansatz",
                "dry": "für trockenes Haar", "dandruff": "gegen Schuppen", "color": "für coloriertes Haar", "gentle": "milde Formel", "heat": "Hitzeschutz"},
        "note": "Die Auswahl beruht auf Produktnamen, veröffentlichten Inhaltsstofflisten und heutigen Preisen und ist keine medizinische Beratung. Prüfen Sie bei Allergien das Etikett und gehen Sie bei Haarausfall oder Kopfhautproblemen zu einem Arzt oder Dermatologen.",
        "btn": "Meine Haarroutine zeigen"},
},
"body": {
 "en": {"title": "Find my body care routine: free quiz with the best prices | Butyfy",
        "desc": "Answer 3 questions and get a body wash, moisturizer, deodorant, body sunscreen and extra care that suit your skin and budget, at the best price.",
        "h1": "Find my body care routine", "crumb": "Body care quiz",
        "sub": "Answer 3 quick questions. We pick a body wash, moisturizer, deodorant, body sunscreen and one extra that fit your skin and budget, at the best price we can find in your country.",
        "q": [("type", "1. What is the skin on your body like?", [("dry", "Dry"), ("rough", "Very dry, rough or bumpy"), ("normal", "Normal"), ("sensitive", "Sensitive or easily irritated"), ("oily", "Oily, with some breakouts")]),
              ("goal", "2. What would you most like to improve?", [("soft", "Soft, hydrated skin"), ("smooth", "Smoother skin, fewer bumps"), ("glow", "Glow and even tone"),
                                                                    ("calm", "Less itching and tightness"), ("fresh", "Feeling fresh all day"), ("breakouts", "Back and body breakouts")])],
        "steps": {"wash": "Body wash", "moisturize": "Body moisturizer", "deodorant": "Deodorant", "sun": "Body sunscreen", "extra": "Extra care"},
        "why": {"dry": "for dry skin", "rough": "smoothing", "sensitive": "gentle formula", "glow": "for glow", "fresh": "long-lasting freshness",
                "breakouts": "for blemish-prone skin", "natural": "aluminium-free"},
        "note": "Picks are based on product names, published ingredient lists and today&rsquo;s prices, not medical advice. Patch-test new products, and see a doctor or dermatologist for skin problems.",
        "btn": "Show my body routine"},
 "fr": {"title": "Ma routine corps : quiz gratuit avec les meilleurs prix | Butyfy",
        "desc": "Répondez à 3 questions et recevez gel douche, hydratant, déodorant, protection solaire corps et soin en plus adaptés à votre peau et à votre budget, au meilleur prix.",
        "h1": "Ma routine corps idéale", "crumb": "Quiz routine corps",
        "sub": "Répondez à 3 questions rapides. Nous choisissons un gel douche, un hydratant, un déodorant, une protection solaire corps et un soin en plus adaptés à votre peau et à votre budget, au meilleur prix trouvé dans votre pays.",
        "q": [("type", "1. Comment est la peau de votre corps ?", [("dry", "Sèche"), ("rough", "Très sèche, rugueuse ou granuleuse"), ("normal", "Normale"), ("sensitive", "Sensible ou vite irritée"), ("oily", "Grasse, avec quelques boutons")]),
              ("goal", "2. Que voulez-vous surtout améliorer ?", [("soft", "Une peau douce et hydratée"), ("smooth", "Une peau plus lisse"), ("glow", "Éclat et teint uniforme"),
                                                                  ("calm", "Moins de tiraillements et de démangeaisons"), ("fresh", "Rester frais toute la journée"), ("breakouts", "Boutons dans le dos et sur le corps")])],
        "steps": {"wash": "Gel douche", "moisturize": "Hydratant corps", "deodorant": "Déodorant", "sun": "Protection solaire corps", "extra": "Soin en plus"},
        "why": {"dry": "pour peau sèche", "rough": "lissant", "sensitive": "formule douce", "glow": "pour l’éclat", "fresh": "fraîcheur longue durée",
                "breakouts": "pour peau à imperfections", "natural": "sans sels d’aluminium"},
        "note": "Sélection basée sur le nom des produits, les listes d&rsquo;ingrédients publiées et les prix du jour, pas un avis médical. Testez d&rsquo;abord les nouveaux produits et consultez un médecin ou un dermatologue pour tout problème de peau.",
        "btn": "Voir ma routine corps"},
 "es": {"title": "Mi rutina corporal: test gratis con los mejores precios | Butyfy",
        "desc": "Responde 3 preguntas y te recomendamos gel de ducha, crema corporal, desodorante, protector solar corporal y un cuidado extra para tu piel y presupuesto, al mejor precio.",
        "h1": "Mi rutina corporal ideal", "crumb": "Test de rutina corporal",
        "sub": "Responde 3 preguntas rápidas. Elegimos gel de ducha, crema corporal, desodorante, protector solar corporal y un cuidado extra para tu piel y tu presupuesto, al mejor precio que encontramos en tu país.",
        "q": [("type", "1. ¿Cómo es la piel de tu cuerpo?", [("dry", "Seca"), ("rough", "Muy seca, áspera o con granitos"), ("normal", "Normal"), ("sensitive", "Sensible o se irrita fácilmente"), ("oily", "Grasa, con algunos granos")]),
              ("goal", "2. ¿Qué te gustaría mejorar más?", [("soft", "Piel suave e hidratada"), ("smooth", "Piel más lisa"), ("glow", "Luminosidad y tono uniforme"),
                                                            ("calm", "Menos tirantez y picor"), ("fresh", "Sentirme fresca/o todo el día"), ("breakouts", "Granos en espalda y cuerpo")])],
        "steps": {"wash": "Gel de ducha", "moisturize": "Hidratante corporal", "deodorant": "Desodorante", "sun": "Protector solar corporal", "extra": "Cuidado extra"},
        "why": {"dry": "para piel seca", "rough": "alisante", "sensitive": "fórmula suave", "glow": "para dar luminosidad", "fresh": "frescor duradero",
                "breakouts": "para piel con imperfecciones", "natural": "sin aluminio"},
        "note": "Selección basada en el nombre de los productos, las listas de ingredientes publicadas y los precios de hoy, no es consejo médico. Prueba primero los productos nuevos y consulta a un médico o dermatólogo si tienes problemas de piel.",
        "btn": "Ver mi rutina corporal"},
 "de": {"title": "Meine Körperpflege-Routine: kostenloser Test mit Bestpreisen | Butyfy",
        "desc": "Beantworten Sie 3 Fragen und erhalten Sie Duschgel, Bodylotion, Deo, Sonnenschutz und Extrapflege passend zu Haut und Budget, zum besten Preis.",
        "h1": "Meine ideale Körperpflege-Routine", "crumb": "Körperpflege-Test",
        "sub": "Beantworten Sie 3 kurze Fragen. Wir wählen Duschgel, Bodylotion, Deo, Sonnenschutz für den Körper und eine Extrapflege passend zu Ihrer Haut und Ihrem Budget, zum besten Preis, den wir in Ihrem Land finden.",
        "q": [("type", "1. Wie ist die Haut an Ihrem Körper?", [("dry", "Trocken"), ("rough", "Sehr trocken, rau oder mit Hubbeln"), ("normal", "Normal"), ("sensitive", "Empfindlich oder schnell gereizt"), ("oily", "Fettig, mit Pickeln")]),
              ("goal", "2. Was möchten Sie am meisten verbessern?", [("soft", "Weiche, durchfeuchtete Haut"), ("smooth", "Glattere Haut"), ("glow", "Ausstrahlung und ebenmäßiger Teint"),
                                                                     ("calm", "Weniger Spannen und Jucken"), ("fresh", "Den ganzen Tag frisch"), ("breakouts", "Pickel an Rücken und Körper")])],
        "steps": {"wash": "Duschgel", "moisturize": "Bodylotion oder Körperöl", "deodorant": "Deo", "sun": "Sonnenschutz für den Körper", "extra": "Extrapflege"},
        "why": {"dry": "für trockene Haut", "rough": "glättend", "sensitive": "milde Formel", "glow": "für Ausstrahlung", "fresh": "lang anhaltende Frische",
                "breakouts": "für unreine Haut", "natural": "ohne Aluminium"},
        "note": "Die Auswahl beruht auf Produktnamen, veröffentlichten Inhaltsstofflisten und heutigen Preisen und ist keine medizinische Beratung. Testen Sie neue Produkte zuerst an einer kleinen Stelle und gehen Sie bei Hautproblemen zu einem Arzt oder Dermatologen.",
        "btn": "Meine Körperroutine zeigen"},
},
}
UI = {
 "en": {"budget": "3. Budget per product", "b15": "Under $15 / £15 / €15", "b30": "Under 30", "b0": "No limit", "top": "Top pick", "alt": "Alternative", "feat": "Featured",
        "why": "Why: ", "see": "See prices", "save": "Save", "saved": "Saved", "at": "at", "total": "Top picks total: ", "partial": " (for the {n} with a price today)",
        "none": "No matches with this budget yet. Try a higher budget.", "loading": "Loading products, try again in a second.",
        "tabs": "More quizzes", "skin": "Skin", "hair": "Hair", "body": "Body"},
 "fr": {"budget": "3. Budget par produit", "b15": "Moins de 15 € / 15 £ / 15 $", "b30": "Moins de 30", "b0": "Pas de limite", "top": "Notre choix", "alt": "Autre option", "feat": "En vedette",
        "why": "Pourquoi : ", "see": "Voir les prix", "save": "Enregistrer", "saved": "Enregistré", "at": "chez", "total": "Total de nos choix : ", "partial": " (pour les {n} avec un prix aujourd’hui)",
        "none": "Aucun résultat avec ce budget. Essayez un budget plus élevé.", "loading": "Chargement des produits, réessayez dans une seconde.",
        "tabs": "Autres quiz", "skin": "Peau", "hair": "Cheveux", "body": "Corps"},
 "es": {"budget": "3. Presupuesto por producto", "b15": "Menos de 15 € / 15 £ / 15 $", "b30": "Menos de 30", "b0": "Sin límite", "top": "Nuestra elección", "alt": "Alternativa", "feat": "Destacado",
        "why": "Por qué: ", "see": "Ver precios", "save": "Guardar", "saved": "Guardado", "at": "en", "total": "Total de nuestras elecciones: ", "partial": " (de los {n} con precio hoy)",
        "none": "No hay resultados con este presupuesto. Prueba con uno más alto.", "loading": "Cargando productos, inténtalo de nuevo en un segundo.",
        "tabs": "Más tests", "skin": "Piel", "hair": "Pelo", "body": "Cuerpo"},
 "de": {"budget": "3. Budget pro Produkt", "b15": "Unter 15 € / 15 £ / 15 $", "b30": "Unter 30", "b0": "Kein Limit", "top": "Unsere Wahl", "alt": "Alternative", "feat": "Empfohlen",
        "why": "Warum: ", "see": "Preise ansehen", "save": "Merken", "saved": "Gemerkt", "at": "bei", "total": "Summe unserer Auswahl: ", "partial": " (für die {n} mit heutigem Preis)",
        "none": "Keine Treffer mit diesem Budget. Versuchen Sie ein höheres Budget.", "loading": "Produkte werden geladen, bitte gleich noch einmal versuchen.",
        "tabs": "Weitere Tests", "skin": "Haut", "hair": "Haare", "body": "Körper"},
}
PATHS = {"skin": "/routine.html", "hair": "/routine-hair.html", "body": "/routine-body.html"}


def tabs(x, kind, lang):
    """Skin / Hair / Body switcher at the top of every quiz page. The skincare quiz is English only for now."""
    u = UI[lang]
    out = []
    for k in ("skin", "hair", "body"):
        href = PATHS[k] if k == "skin" else x.bs.lpath(lang, PATHS[k])
        cur = ' aria-current="page" style="background:var(--accent);border-color:var(--accent);color:#fff;font-weight:700"' if k == kind else ""
        out.append(f'<a href="{href}"{cur}>{x.e(u[k])}</a>')
    return f'<nav class="xstrip" aria-label="{x.e(u["tabs"])}" style="margin:0 0 14px">{"".join(out)}</nav>'


def items_for(x, cat, steps, tagmap, actmap):
    out = {}
    for key, subs, inc, exc in steps:
        lst = []
        for p in sorted(x.PRODS, key=x.RANK):
            if p["sub"] not in subs or not x.english(p):
                continue
            if p["cat"] != cat and not (cat == "body" and p["cat"] == "skin" and p["sub"] == "Sunscreen"
                                        and re.search(r"body|sport|spray|family|kids|beach|ultra|general protection", p["name"], re.I)
                                        and not re.search(r"face|facial|visage|gesicht|tint|stick", p["name"], re.I)):
                continue
            feat = p["brand"] == x.bs.FEATURED_BRAND
            if not (feat or p.get("rank") or x.any_price(p) or x.ingredients(p)):
                continue
            name = p["brand"] + " " + p["name"]
            if inc and not re.search(inc, name, re.I) and not feat:
                continue
            if exc and re.search(exc, name, re.I) and not feat:
                continue
            tags = {t for t, rx in tagmap.items() if re.search(rx, name, re.I)}
            tags |= {actmap[a] for a in x.actives(p) if a in actmap}
            if key in STEP_TAGS:
                tags &= STEP_TAGS[key]
            free = x.badges(p)[0]
            if "Fragrance-free" in free:
                tags.add("gentle" if cat == "hair" else "sensitive")  # every step allows these
            if cat == "hair" and "Sulfate-free" in free:
                tags.add("gentle")
            lst.append({"id": p["id"], "b": p["brand"], "n": x.bs.sizes(p["name"]), "img": p.get("image") or "", "r": p.get("rank") or 9999,
                        "t": sorted(tags), "pr": x.price_map(p), **({"f": 1} if feat else {})})
        # keep the best 160 plus every Celixi product
        keep = [i for i in lst if not i.get("f")][:160] + [i for i in lst if i.get("f")]
        out[key] = keep
    return out


def build(x):
    ver = hashlib.md5(open("static/quiz.js", "rb").read()).hexdigest()[:8]
    for kind, cat, steps, tagmap, actmap in (("hair", "hair", HAIR_STEPS, HAIR_TAGS, HAIR_ACTIVES), ("body", "body", BODY_STEPS, BODY_TAGS, BODY_ACTIVES)):
        data = items_for(x, cat, steps, tagmap, actmap)
        with open(f"dist/data/routine-{kind}.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        for lang in LANGS:
            if lang != "en" and lang not in x.bs.I18N:
                continue
            t, u = T[kind][lang], UI[lang]
            qs = "".join(f'<fieldset><legend>{x.e(leg)}</legend>' + "".join(
                f'<label><input type="radio" name="{name}" value="{v}"{" required" if i == 0 else ""}> {x.e(lab)}</label>' for i, (v, lab) in enumerate(opts)) + "</fieldset>"
                for name, leg, opts in t["q"])
            qs += (f'<fieldset><legend>{x.e(u["budget"])}</legend><label><input type="radio" name="budget" value="15" required> {x.e(u["b15"])}</label>'
                   f'<label><input type="radio" name="budget" value="30"> {x.e(u["b30"])}</label><label><input type="radio" name="budget" value="0"> {x.e(u["b0"])}</label></fieldset>')
            cfg = {"kind": kind, "steps": [[k, t["steps"][k]] for k, *_ in steps], "why": t["why"], "ui": {k: u[k] for k in ("top", "alt", "feat", "why", "see", "save", "saved", "at", "total", "partial", "none", "loading")},
                   **SCORE[kind]}
            cfg_js = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")
            body = (tabs(x, kind, lang)
                    + f'<h1 class="display" style="font-size:clamp(28px,4vw,44px)">{x.e(t["h1"])}</h1><p class="sub">{x.e(t["sub"])}</p>'
                    + f'<form id="quiz" class="xquiz">{qs}<button type="submit" class="xbtn">{x.e(t["btn"])}</button></form>'
                    + '<div id="routine" aria-live="polite"></div>'
                    + f'<p class="xnote" style="margin-top:20px">{t["note"]}</p>'
                    + f'<script type="application/json" id="quiz-cfg">{cfg_js}</script>'
                    + f'<script src="/quiz.js?v={ver}" defer></script>')
            path = x.bs.lpath(lang, PATHS[kind])
            x.page(path, t["title"], t["desc"], body, ld=[x.crumbs(t["crumb"], path)], lang=lang, alts=PATHS[kind])
