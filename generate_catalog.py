"""
generate_catalog.py — Generatore del catalogo prodotti locale.

Produce `products.json` con 1000 prodotti realistici e coerenti col modello
`models.schemas.Product`. Distribuzione richiesta:

    200  scarpe
    100  occhiali
    100  macchine (tutte sotto gli 80.000 €)
    600  mix (elettronica, abbigliamento, casa, sport, accessori, bellezza)
    ─────
   1000  totale

Deterministico: usa un seed fisso, quindi rigenera sempre lo stesso catalogo.
Esecuzione:  python generate_catalog.py
"""
import json
import random
import urllib.parse
from pathlib import Path

random.seed(42)

OUT_PATH = Path(__file__).parent / "products.json"
CURRENCY = "eur"

# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────

_pid = 0
products: list[dict] = []


# Parole chiave per recuperare una foto reale on-topic da LoremFlickr.
# Mappate per sottocategoria; fallback sulla categoria. (Le foto le carica
# il BROWSER quando si apre l'app: nessuna chiamata di rete da questo script.)
_IMG_KEYWORDS = {
    # scarpe
    "sneakers": "sneakers", "running": "running,shoes", "calcio": "soccer,shoes",
    "skate": "skate,shoes", "trekking": "hiking,boots", "fitness": "sport,shoes",
    "stivali": "boots", "casual": "shoes", "eleganti": "leather,shoes", "sandali": "sandals",
    # occhiali
    "occhiali da sole": "sunglasses", "occhiali da vista": "eyeglasses",
    "occhiali sportivi": "sunglasses,sport",
    # elettronica
    "smartphone": "smartphone", "laptop": "laptop", "cuffie": "headphones",
    "auricolari": "earbuds", "tablet": "tablet", "smartwatch": "smartwatch",
    "tv": "television", "monitor": "computer,monitor", "mouse": "computer,mouse",
    "tastiere": "keyboard", "fotocamere": "camera", "console": "gameconsole",
    "powerbank": "powerbank", "ssd": "harddrive", "hard disk": "harddrive",
    # abbigliamento
    "jeans": "jeans", "felpe": "hoodie", "giacche": "jacket", "magliette": "tshirt",
    "camicie": "shirt", "maglioni": "sweater", "pantaloni": "trousers",
    "vestiti": "dress", "cappotti": "coat",
    # casa
    "aspirapolvere": "vacuum,cleaner", "caffettiere": "coffeemaker", "friggitrici": "airfryer",
    "frullatori": "blender", "lavatrici": "washingmachine", "ferri da stiro": "iron",
    "smart home": "smarthome", "arredamento": "furniture", "materassi": "mattress",
    "pentole": "cookware", "tostapane": "toaster", "bollitori": "kettle",
    "robot da cucina": "kitchen,mixer",
    # sport
    "tennis": "tennis,racket", "ciclismo": "bicycle", "nuoto": "swimming",
    "padel": "padel", "campeggio": "camping,tent",
    # accessori
    "zaini": "backpack", "borse": "handbag", "orologi": "wristwatch", "valigie": "suitcase",
    "portafogli": "wallet", "cinture": "belt", "cappelli": "hat", "sciarpe": "scarf",
    # bellezza
    "profumi": "perfume", "skincare": "skincare", "makeup": "makeup", "cura persona": "grooming",
}
_IMG_CATEGORY_FALLBACK = {
    "scarpe": "shoes", "occhiali": "glasses", "macchine": "car",
    "elettronica": "electronics", "abbigliamento": "clothing", "casa": "appliance",
    "sport": "sport", "accessori": "accessories", "bellezza": "cosmetics",
}


def _img(category: str, subcategory: str, brand: str, pid: int) -> str:
    """URL LoremFlickr: foto reale per parola chiave, fissata da `lock` (deterministica)."""
    if category == "macchine":
        kw = f"{brand.lower().replace(' ', '')},car"   # es. 'volkswagen,car'
    else:
        kw = _IMG_KEYWORDS.get(subcategory) or _IMG_CATEGORY_FALLBACK.get(category, "product")
    kw_enc = urllib.parse.quote(kw, safe=",")
    return f"https://loremflickr.com/400/400/{kw_enc}?lock={pid}"


def _stock() -> int:
    # ~10% esauriti, il resto disponibile con scorte varie
    return random.choices(
        [0, random.randint(1, 8), random.randint(9, 60), random.randint(61, 250)],
        weights=[1, 3, 5, 4],
    )[0]


def _rating() -> float:
    # distribuzione realistica: pochi sotto 4.0, picco su 4.2–4.8
    return round(random.choices(
        [random.uniform(3.6, 4.0), random.uniform(4.0, 4.6), random.uniform(4.6, 5.0)],
        weights=[2, 6, 3],
    )[0], 1)


def add(name, category, subcategory, price, brand, tags, sizes, colors, description,
        bg="1a1a2e", source="Amazon"):
    global _pid
    _pid += 1
    products.append({
        "id": f"prod_{_pid:04d}",
        "name": name,
        "category": category,
        "subcategory": subcategory,
        "price": round(float(price), 2),
        "currency": CURRENCY,
        "brand": brand,
        "tags": tags,
        "sizes": sizes,
        "colors": colors,
        "rating": _rating(),
        "reviews": random.randint(8, 7800),
        "stock": _stock(),
        "description": description,
        "image_url": _img(category, subcategory, brand, _pid),
        "source": source,
    })


# Sinonimi di categoria per arricchire i tag (la ricerca è full-text sui tag)
_CATEGORY_SYNONYMS = {
    "scarpe":       ["scarpe", "calzature", "scarpa"],
    "occhiali":     ["occhiali", "occhiale", "eyewear"],
    "macchine":     ["auto", "macchina", "automobile", "vettura"],
    "elettronica":  ["elettronica", "tech", "tecnologia"],
    "abbigliamento": ["abbigliamento", "vestiti", "moda"],
    "casa":         ["casa", "elettrodomestici", "arredamento"],
    "sport":        ["sport", "fitness", "allenamento"],
    "accessori":    ["accessori"],
    "bellezza":     ["bellezza", "beauty", "cosmetici"],
}


def build_tags(category, subcategory, brand, model, *extra) -> list[str]:
    tags = set(_CATEGORY_SYNONYMS.get(category, [category]))
    for token in str(subcategory).split():
        tags.add(token.lower())
    tags.add(brand.lower())
    for token in str(model).lower().split():
        if len(token) > 2 and not token.isdigit():
            tags.add(token)
    for e in extra:
        for token in str(e).lower().split():
            if len(token) > 2 and not token.isdigit():
                tags.add(token)
    return sorted(tags)


def round_robin(target, base_items, variants):
    """Genera `target` coppie (base, variante) tutte distinte (target <= len(base)*len(variants))."""
    L = len(base_items)
    capacity = L * len(variants)
    if target > capacity:
        raise ValueError(
            f"round_robin: target {target} > capacità {capacity} "
            f"({L} modelli × {len(variants)} varianti): genererebbe nomi duplicati."
        )
    for i in range(target):
        base = base_items[i % L]
        variant = variants[(i // L) % len(variants)]
        yield base, variant


# ──────────────────────────────────────────────────────────────
# 1) SCARPE — 200
# ──────────────────────────────────────────────────────────────

SHOE_MODELS = [
    # (brand, modello, subcategoria, prezzo base)
    ("Nike", "Air Max 270", "sneakers", 129.99),
    ("Nike", "Air Force 1", "sneakers", 119.99),
    ("Nike", "Pegasus 41", "running", 139.99),
    ("Nike", "Dunk Low", "sneakers", 119.99),
    ("Nike", "Mercurial Vapor", "calcio", 249.99),
    ("Nike", "Blazer Mid 77", "sneakers", 109.99),
    ("Adidas", "Ultraboost Light", "running", 179.99),
    ("Adidas", "Stan Smith", "sneakers", 99.99),
    ("Adidas", "Samba OG", "sneakers", 109.99),
    ("Adidas", "Gazelle", "sneakers", 99.99),
    ("Adidas", "Predator Elite", "calcio", 279.99),
    ("Adidas", "Forum Low", "sneakers", 119.99),
    ("Puma", "Suede Classic", "sneakers", 84.99),
    ("Puma", "RS-X", "sneakers", 119.99),
    ("Puma", "Future Ultimate", "calcio", 199.99),
    ("New Balance", "574", "sneakers", 109.99),
    ("New Balance", "990v6", "running", 219.99),
    ("New Balance", "Fresh Foam X 1080", "running", 179.99),
    ("Asics", "Gel-Kayano 31", "running", 189.99),
    ("Asics", "Gel-Nimbus 26", "running", 179.99),
    ("Asics", "Gel-Lyte III", "sneakers", 119.99),
    ("Reebok", "Classic Leather", "sneakers", 89.99),
    ("Reebok", "Nano X4", "fitness", 139.99),
    ("Converse", "Chuck Taylor All Star", "sneakers", 69.99),
    ("Converse", "Chuck 70 High", "sneakers", 99.99),
    ("Vans", "Old Skool", "skate", 79.99),
    ("Vans", "Sk8-Hi", "skate", 89.99),
    ("Vans", "Authentic", "skate", 64.99),
    ("Saucony", "Endorphin Speed 4", "running", 169.99),
    ("Saucony", "Triumph 22", "running", 159.99),
    ("Brooks", "Ghost 16", "running", 149.99),
    ("Brooks", "Glycerin 21", "running", 159.99),
    ("Hoka", "Clifton 9", "running", 144.99),
    ("Hoka", "Bondi 8", "running", 169.99),
    ("Salomon", "XT-6", "trekking", 199.99),
    ("Salomon", "Speedcross 6", "trekking", 139.99),
    ("Timberland", "6-Inch Premium", "stivali", 199.99),
    ("Dr. Martens", "1460", "stivali", 189.99),
    ("Clarks", "Desert Boot", "casual", 129.99),
    ("Geox", "Nebula", "casual", 109.99),
    ("Geox", "Spherica", "sneakers", 119.99),
    ("Diadora", "N9000", "sneakers", 119.99),
    ("Fila", "Disruptor II", "sneakers", 99.99),
    ("Under Armour", "HOVR Phantom", "running", 149.99),
    ("Jordan", "Air Jordan 1 Mid", "sneakers", 139.99),
    ("Jordan", "Air Jordan 4", "sneakers", 209.99),
    ("On", "Cloudmonster", "running", 169.99),
    ("On", "Cloud 5", "running", 149.99),
    ("Lacoste", "Carnaby Evo", "casual", 99.99),
    ("Tod's", "Gommino", "eleganti", 379.99),
    ("Birkenstock", "Arizona", "sandali", 99.99),
    ("Crocs", "Classic Clog", "sandali", 49.99),
    ("Mizuno", "Wave Rider 28", "running", 149.99),
    ("Skechers", "Go Walk 7", "casual", 79.99),
    ("Superga", "2750 Cotu", "sneakers", 64.99),
    ("Veja", "V-10", "sneakers", 129.99),
    ("Premiata", "Lander", "sneakers", 269.99),
    ("Hogan", "Interactive", "sneakers", 299.99),
    ("Golden Goose", "Super-Star", "sneakers", 399.99),
]

SHOE_COLORWAYS = [
    "Nero/Bianco", "Triple Nero", "Bianco/Oro", "Grigio/Blu", "Rosso/Nero",
    "Verde Militare", "Blu Navy", "Beige Sabbia", "Bianco/Argento", "Antracite",
]
SHOE_SIZES = ["EU 39", "EU 40", "EU 41", "EU 42", "EU 43", "EU 44", "EU 45", "EU 46"]
SHOE_SOURCES = ["Zalando", "Amazon", "Foot Locker", "About You", "Snipes"]

_SHOE_DESC = {
    "running": "Scarpa da running con ammortizzazione reattiva e tomaia traspirante per allenamenti su lunga distanza.",
    "sneakers": "Sneaker iconica dallo stile streetwear, comoda per l'uso quotidiano in città.",
    "calcio": "Scarpa da calcio con tacchetti per massima trazione e tocco di palla preciso sull'erba.",
    "skate": "Calzatura da skate con suola vulcanizzata e tomaia resistente all'abrasione.",
    "trekking": "Scarpa da trail con grip aggressivo e protezione per terreni tecnici e sentieri di montagna.",
    "fitness": "Scarpa stabile per allenamento funzionale, cross-training e sollevamento pesi.",
    "stivali": "Stivale robusto in pelle premium, impermeabile e adatto a ogni stagione.",
    "casual": "Calzatura casual versatile, perfetta da abbinare a un look informale.",
    "eleganti": "Scarpa elegante in pelle pregiata, ideale per occasioni formali.",
    "sandali": "Modello comodo e leggero, ideale per la stagione calda e il tempo libero.",
}

for (brand, model, sub, base), color in round_robin(200, SHOE_MODELS, SHOE_COLORWAYS):
    price = base * random.uniform(0.92, 1.10)
    sizes = SHOE_SIZES[random.randint(0, 2):random.randint(6, 8)]
    colors = [c.strip() for c in color.replace("/", " ").split()]
    add(
        name=f"{brand} {model} — {color}",
        category="scarpe", subcategory=sub, price=price, brand=brand,
        tags=build_tags("scarpe", sub, brand, model, color),
        sizes=sizes or SHOE_SIZES[:5], colors=colors,
        description=_SHOE_DESC.get(sub, "Calzatura di qualità per ogni esigenza."),
        bg="1a1a2e", source=random.choice(SHOE_SOURCES),
    )


# ──────────────────────────────────────────────────────────────
# 2) OCCHIALI — 100
# ──────────────────────────────────────────────────────────────

GLASS_MODELS = [
    ("Ray-Ban", "Aviator Classic", "occhiali da sole", 159.0),
    ("Ray-Ban", "Wayfarer", "occhiali da sole", 149.0),
    ("Ray-Ban", "Clubmaster", "occhiali da sole", 169.0),
    ("Ray-Ban", "Justin", "occhiali da sole", 139.0),
    ("Ray-Ban", "Hexagonal", "occhiali da sole", 179.0),
    ("Ray-Ban", "Round Metal", "occhiali da sole", 164.0),
    ("Oakley", "Holbrook", "occhiali da sole", 139.0),
    ("Oakley", "Frogskins", "occhiali da sole", 129.0),
    ("Oakley", "Radar EV Path", "occhiali sportivi", 219.0),
    ("Oakley", "Sutro", "occhiali sportivi", 169.0),
    ("Persol", "649", "occhiali da sole", 229.0),
    ("Persol", "714 Steve McQueen", "occhiali da sole", 329.0),
    ("Gucci", "GG0061S", "occhiali da sole", 289.0),
    ("Prada", "Linea Rossa", "occhiali da sole", 269.0),
    ("Versace", "Medusa", "occhiali da sole", 219.0),
    ("Dolce & Gabbana", "DG4416", "occhiali da sole", 199.0),
    ("Police", "Origins", "occhiali da sole", 119.0),
    ("Carrera", "1054/S", "occhiali da sole", 129.0),
    ("Hawkers", "One", "occhiali da sole", 39.0),
    ("Hawkers", "Sixgon", "occhiali da sole", 49.0),
    ("Polaroid", "PLD 2118", "occhiali da sole", 59.0),
    ("Maui Jim", "Red Sands", "occhiali da sole", 259.0),
    ("Serengeti", "Carlo", "occhiali da sole", 199.0),
    ("Arnette", "Fry", "occhiali da sole", 89.0),
    ("Vogue", "VO5239", "occhiali da vista", 99.0),
    ("Ray-Ban", "RX5154 Clubmaster Optics", "occhiali da vista", 149.0),
    ("Oakley", "Crosslink", "occhiali da vista", 159.0),
    ("Prada", "PR 14WV", "occhiali da vista", 249.0),
    ("Tom Ford", "FT5634-B", "occhiali da vista", 299.0),
    ("Smith", "Lowdown 2", "occhiali sportivi", 149.0),
]

GLASS_VARIANTS = [
    "Lenti G-15 Verdi", "Lenti Specchiate Oro", "Lenti Polarizzate Nere",
    "Lenti Sfumate Marroni", "Lenti Blu Specchiate", "Montatura Havana",
    "Montatura Nera Lucida", "Lenti Fotocromatiche",
]
GLASS_COLORS = ["Nero", "Tartaruga", "Oro", "Argento", "Havana", "Trasparente", "Blu Navy", "Verde"]
GLASS_SOURCES = ["Salmoiraghi & Viganò", "Amazon", "Ottica Avanzi", "Sunglass Hut", "VisionOttica"]

for (brand, model, sub, base), variant in round_robin(100, GLASS_MODELS, GLASS_VARIANTS):
    price = base * random.uniform(0.9, 1.12)
    colors = random.sample(GLASS_COLORS, k=random.randint(2, 4))
    if "vista" in sub:
        desc = "Occhiali da vista dalla montatura leggera e resistente, lenti antiriflesso personalizzabili."
    elif "sportivi" in sub:
        desc = "Occhiali sportivi avvolgenti con lenti ad alto contrasto e protezione UV400 totale."
    else:
        desc = "Occhiali da sole con protezione UV400 e lenti di alta qualità: stile senza tempo."
    add(
        name=f"{brand} {model} — {variant}",
        category="occhiali", subcategory=sub, price=price, brand=brand,
        tags=build_tags("occhiali", sub, brand, model, variant, "sole" if "sole" in sub else "vista"),
        sizes=["Taglia Unica"], colors=colors, description=desc,
        bg="2d2d44", source=random.choice(GLASS_SOURCES),
    )


# ──────────────────────────────────────────────────────────────
# 3) MACCHINE — 100  (tutte sotto 80.000 €)
# ──────────────────────────────────────────────────────────────

CAR_MODELS = [
    # (brand, modello, subcategoria, prezzo base €)
    ("Fiat", "500", "utilitaria", 16500), ("Fiat", "Panda", "utilitaria", 15000),
    ("Fiat", "Tipo", "berlina", 19500), ("Fiat", "600e", "suv elettrica", 32000),
    ("Volkswagen", "Golf", "berlina", 28500), ("Volkswagen", "Polo", "utilitaria", 21000),
    ("Volkswagen", "T-Roc", "suv", 30000), ("Volkswagen", "ID.3", "elettrica", 39000),
    ("Volkswagen", "Tiguan", "suv", 38000), ("Volkswagen", "Passat", "station wagon", 41000),
    ("Toyota", "Yaris", "utilitaria", 20500), ("Toyota", "Corolla", "berlina", 29000),
    ("Toyota", "C-HR", "suv", 34000), ("Toyota", "RAV4", "suv", 42000),
    ("Toyota", "Aygo X", "utilitaria", 17500), ("Toyota", "Yaris Cross", "suv", 27000),
    ("Renault", "Clio", "utilitaria", 18500), ("Renault", "Captur", "suv", 24000),
    ("Renault", "Megane E-Tech", "elettrica", 41000), ("Renault", "Austral", "suv", 36000),
    ("Peugeot", "208", "utilitaria", 19000), ("Peugeot", "e-208", "elettrica", 35000),
    ("Peugeot", "2008", "suv", 26000), ("Peugeot", "308", "berlina", 29500),
    ("Peugeot", "3008", "suv", 38000), ("Citroën", "C3", "utilitaria", 16000),
    ("Citroën", "C4", "berlina", 25000), ("Citroën", "C5 Aircross", "suv", 33000),
    ("Ford", "Puma", "suv", 26500), ("Ford", "Focus", "berlina", 27000),
    ("Ford", "Kuga", "suv", 35000), ("Ford", "Fiesta", "utilitaria", 19500),
    ("Opel", "Corsa", "utilitaria", 18000), ("Opel", "Astra", "berlina", 27500),
    ("Opel", "Mokka", "suv", 26000), ("Opel", "Grandland", "suv", 34000),
    ("Audi", "A1", "utilitaria", 26000), ("Audi", "A3", "berlina", 34000),
    ("Audi", "Q2", "suv", 36000), ("Audi", "Q3", "suv", 45000),
    ("Audi", "A4", "berlina", 46000), ("BMW", "Serie 1", "berlina", 35000),
    ("BMW", "X1", "suv", 44000), ("BMW", "Serie 2 Active Tourer", "monovolume", 40000),
    ("BMW", "X2", "suv", 48000), ("Mercedes", "Classe A", "berlina", 36000),
    ("Mercedes", "Classe B", "monovolume", 38000), ("Mercedes", "GLA", "suv", 45000),
    ("Mercedes", "CLA", "coupé", 47000), ("Skoda", "Fabia", "utilitaria", 18500),
    ("Skoda", "Octavia", "station wagon", 29000), ("Skoda", "Kamiq", "suv", 25000),
    ("Skoda", "Karoq", "suv", 32000), ("Skoda", "Enyaq", "elettrica", 45000),
    ("SEAT", "Ibiza", "utilitaria", 19000), ("SEAT", "Leon", "berlina", 26000),
    ("SEAT", "Arona", "suv", 24000), ("SEAT", "Ateca", "suv", 30000),
    ("Cupra", "Formentor", "suv", 38000), ("Cupra", "Born", "elettrica", 40000),
    ("Kia", "Picanto", "utilitaria", 16000), ("Kia", "Ceed", "berlina", 24000),
    ("Kia", "Sportage", "suv", 34000), ("Kia", "Niro", "ibrida", 36000),
    ("Kia", "EV6", "elettrica", 48000), ("Hyundai", "i20", "utilitaria", 19000),
    ("Hyundai", "i30", "berlina", 25000), ("Hyundai", "Tucson", "suv", 35000),
    ("Hyundai", "Kona", "suv", 28000), ("Hyundai", "Ioniq 5", "elettrica", 47000),
    ("Mazda", "Mazda2", "utilitaria", 19500), ("Mazda", "Mazda3", "berlina", 27000),
    ("Mazda", "CX-30", "suv", 30000), ("Mazda", "CX-5", "suv", 37000),
    ("Mazda", "MX-5", "coupé", 34000), ("Nissan", "Micra", "utilitaria", 18000),
    ("Nissan", "Juke", "suv", 25000), ("Nissan", "Qashqai", "suv", 33000),
    ("Nissan", "Leaf", "elettrica", 37000), ("Dacia", "Sandero", "utilitaria", 12500),
    ("Dacia", "Duster", "suv", 19000), ("Dacia", "Jogger", "monovolume", 20000),
    ("Dacia", "Spring", "elettrica", 22000), ("Tesla", "Model 3", "elettrica", 42000),
    ("Tesla", "Model Y", "suv elettrica", 46000), ("Volvo", "EX30", "elettrica", 38000),
    ("Volvo", "XC40", "suv", 45000), ("Volvo", "V60", "station wagon", 48000),
    ("Mini", "Cooper", "utilitaria", 27000), ("Mini", "Countryman", "suv", 37000),
    ("Jeep", "Avenger", "suv", 27000), ("Jeep", "Renegade", "suv", 30000),
    ("Jeep", "Compass", "suv", 38000), ("Alfa Romeo", "Tonale", "suv", 40000),
    ("Alfa Romeo", "Junior", "suv", 30000), ("DS", "DS 3", "suv", 28000),
    ("DS", "DS 4", "berlina", 36000), ("Honda", "Jazz", "utilitaria", 24000),
    ("Honda", "HR-V", "suv", 33000), ("Honda", "Civic", "berlina", 35000),
]

CAR_TRIMS = [
    ("Life", 0, "benzina 1.0"), ("Style", 1800, "benzina 1.2 turbo"),
    ("Business", 2600, "diesel 1.6"), ("GT Line", 4200, "mild hybrid"),
    ("Sport", 5200, "benzina 1.5 turbo"), ("Hybrid", 3500, "full hybrid"),
    ("Plus", 2200, "GPL"), ("Exclusive", 6000, "full hybrid"),
    ("Edition One", 6800, "elettrico"), ("Advance", 1500, "mild hybrid"),
]
CAR_COLORS = ["Nero Metallizzato", "Bianco Perla", "Grigio Titanio", "Rosso Passione",
              "Blu Notte", "Argento Lucido", "Verde Bosco", "Azzurro Cielo"]
CAR_SOURCES = ["AutoScout24", "Subito Motori", "Concessionaria Demo", "Brumbrum", "Automobile.it"]

for i, (brand, model, sub, base) in enumerate(CAR_MODELS):
    trim, delta, engine = CAR_TRIMS[i % len(CAR_TRIMS)]  # cicla i trim per varietà
    if "elettr" in sub or trim == "Edition One":
        engine = "elettrico"
    price = base * random.uniform(0.97, 1.07) + delta
    price = min(price, 78900)        # safety: sempre sotto gli 80.000 €
    price = round(price / 50) * 50   # prezzi auto arrotondati a multipli di 50
    color = random.choice(CAR_COLORS)
    desc = (
        f"{brand} {model} allestimento {trim}, motore {engine}. "
        f"Vettura {sub} pronta consegna, km 0, garanzia ufficiale 24 mesi."
    )
    add(
        name=f"{brand} {model} {trim}",
        category="macchine", subcategory=sub, price=price, brand=brand,
        tags=build_tags("macchine", sub, brand, model, trim, engine),
        sizes=[], colors=[color], description=desc,
        bg="0f2027", source=random.choice(CAR_SOURCES),
    )


# ──────────────────────────────────────────────────────────────
# 4) MIX — 600  (elettronica, abbigliamento, casa, sport, accessori, bellezza)
# ──────────────────────────────────────────────────────────────

GENERIC_COLORS = ["Nero", "Bianco", "Grigio", "Blu", "Rosso", "Verde", "Beige",
                  "Argento", "Oro Rosa", "Antracite", "Azzurro", "Bordeaux"]
APPAREL_SIZES = ["XS", "S", "M", "L", "XL", "XXL"]


def make_mix(target, category, base_items, variants, bg, sources,
             sizes_fn, desc_fn, jitter=0.12):
    for (brand, model, sub, base), variant in round_robin(target, base_items, variants):
        price = base * random.uniform(1 - jitter, 1 + jitter)
        colors = random.sample(GENERIC_COLORS, k=random.randint(2, 4))
        name = f"{brand} {model} {variant}".strip()
        add(
            name=name, category=category, subcategory=sub, price=price, brand=brand,
            tags=build_tags(category, sub, brand, model, variant),
            sizes=sizes_fn(sub), colors=colors, description=desc_fn(brand, model, sub, variant),
            bg=bg, source=random.choice(sources),
        )


# --- 4a) ELETTRONICA — 200 ---
ELEC_MODELS = [
    ("Apple", "iPhone 15", "smartphone", 979), ("Apple", "iPhone 15 Pro", "smartphone", 1239),
    ("Samsung", "Galaxy S24", "smartphone", 899), ("Samsung", "Galaxy A55", "smartphone", 479),
    ("Xiaomi", "Redmi Note 13", "smartphone", 299), ("Google", "Pixel 8", "smartphone", 699),
    ("OnePlus", "12R", "smartphone", 649), ("Motorola", "Edge 50", "smartphone", 399),
    ("Apple", "MacBook Air M3", "laptop", 1349), ("Apple", "MacBook Pro 14", "laptop", 2199),
    ("Dell", "XPS 13", "laptop", 1399), ("Lenovo", "ThinkPad X1", "laptop", 1599),
    ("Asus", "ROG Zephyrus", "laptop", 1899), ("HP", "Pavilion 15", "laptop", 749),
    ("Acer", "Swift Go", "laptop", 899), ("MSI", "Katana 15", "laptop", 1199),
    ("Sony", "WH-1000XM5", "cuffie", 379), ("Bose", "QuietComfort Ultra", "cuffie", 429),
    ("Sennheiser", "Momentum 4", "cuffie", 299), ("JBL", "Tune 770NC", "cuffie", 99),
    ("Apple", "AirPods Pro 2", "auricolari", 279), ("Samsung", "Galaxy Buds3", "auricolari", 179),
    ("Sony", "WF-1000XM5", "auricolari", 299), ("Nothing", "Ear", "auricolari", 149),
    ("Apple", "iPad Air", "tablet", 719), ("Samsung", "Galaxy Tab S9", "tablet", 849),
    ("Lenovo", "Tab P12", "tablet", 399), ("Xiaomi", "Pad 6", "tablet", 349),
    ("Apple", "Watch Series 9", "smartwatch", 449), ("Samsung", "Galaxy Watch 6", "smartwatch", 319),
    ("Garmin", "Forerunner 265", "smartwatch", 499), ("Huawei", "Watch GT4", "smartwatch", 249),
    ("LG", "OLED C4 55", "tv", 1499), ("Samsung", "QLED Q80C 55", "tv", 1199),
    ("Sony", "Bravia X90L 65", "tv", 1799), ("TCL", "C805 50", "tv", 599),
    ("Dell", "UltraSharp U2723", "monitor", 549), ("LG", "UltraGear 27", "monitor", 399),
    ("Samsung", "Odyssey G5", "monitor", 329), ("BenQ", "PD2705U", "monitor", 599),
    ("Logitech", "MX Master 3S", "mouse", 109), ("Razer", "DeathAdder V3", "mouse", 89),
    ("Logitech", "MX Keys S", "tastiere", 129), ("Keychron", "K8 Pro", "tastiere", 99),
    ("Sony", "Alpha A6400", "fotocamere", 999), ("Canon", "EOS R50", "fotocamere", 849),
    ("Fujifilm", "X-T30 II", "fotocamere", 1099), ("GoPro", "Hero 12", "fotocamere", 429),
    ("Sony", "PlayStation 5 Slim", "console", 499), ("Microsoft", "Xbox Series X", "console", 499),
    ("Nintendo", "Switch OLED", "console", 349), ("Anker", "PowerCore 26800", "powerbank", 69),
    ("Samsung", "T7 Shield 1TB", "ssd", 119), ("WD", "My Passport 2TB", "hard disk", 89),
]
ELEC_VARIANTS = ["", "128GB", "256GB", "Edizione 2025"]
make_mix(
    200, "elettronica", ELEC_MODELS, ELEC_VARIANTS, bg="11212d",
    sources=["MediaWorld", "Amazon", "Unieuro", "Euronics", "Apple Store"],
    sizes_fn=lambda sub: [],
    desc_fn=lambda b, m, sub, v: f"{b} {m}: {sub} di ultima generazione, prestazioni elevate e design curato. Garanzia 24 mesi.",
)

# --- 4b) ABBIGLIAMENTO — 130 ---
APPAREL_MODELS = [
    ("Levi's", "501 Original", "jeans", 99), ("Levi's", "511 Slim", "jeans", 89),
    ("Nike", "Sportswear Club", "felpe", 59), ("Adidas", "Trefoil Hoodie", "felpe", 65),
    ("The North Face", "Nuptse 1996", "giacche", 299), ("Carhartt", "Detroit Jacket", "giacche", 199),
    ("Patagonia", "Better Sweater", "maglioni", 129), ("Ralph Lauren", "Polo Custom Fit", "magliette", 99),
    ("Lacoste", "Polo L.12.12", "magliette", 109), ("Tommy Hilfiger", "Logo Tee", "magliette", 39),
    ("Zara", "Blazer Slim", "giacche", 79), ("H&M", "Camicia Oxford", "camicie", 29),
    ("Uniqlo", "Ultra Light Down", "giacche", 79), ("Calvin Klein", "Jeans Skinny", "jeans", 99),
    ("Stone Island", "Felpa Logo", "felpe", 249), ("Moncler", "Maya", "giacche", 1190),
    ("Woolrich", "Arctic Parka", "giacche", 599), ("Napapijri", "Rainforest", "giacche", 199),
    ("Champion", "Reverse Weave", "felpe", 79), ("Dickies", "Work Pant 874", "pantaloni", 59),
    ("Diesel", "Camicia Denim", "camicie", 119), ("Guess", "Vestito Midi", "vestiti", 129),
    ("Mango", "Cappotto Lana", "cappotti", 149), ("Benetton", "Maglione Girocollo", "maglioni", 49),
    ("Jack & Jones", "Chino Slim", "pantaloni", 45), ("Pull & Bear", "T-shirt Stampa", "magliette", 19),
    ("Vans", "Felpa Classic", "felpe", 69), ("Columbia", "Pile Steens", "maglioni", 59),
    ("Superdry", "Giubbotto Bomber", "giacche", 99), ("Hugo Boss", "Camicia Slim", "camicie", 99),
]
APPAREL_VARIANTS = ["", "Edizione Inverno", "Regular Fit", "Slim Fit", "Edizione Estate"]
make_mix(
    130, "abbigliamento", APPAREL_MODELS, APPAREL_VARIANTS, bg="2a1a2e",
    sources=["Zalando", "About You", "Amazon", "Zara", "ASOS"],
    sizes_fn=lambda sub: APPAREL_SIZES[random.randint(0, 1):random.randint(4, 6)],
    desc_fn=lambda b, m, sub, v: f"{b} {m}: capo {sub} dal taglio curato, tessuto di qualità e comfort tutto il giorno.",
)

# --- 4c) CASA — 110 ---
HOME_MODELS = [
    ("Dyson", "V15 Detect", "aspirapolvere", 699), ("Rowenta", "X-Force Flex", "aspirapolvere", 349),
    ("iRobot", "Roomba j7", "aspirapolvere", 599), ("De'Longhi", "Magnifica Evo", "caffettiere", 449),
    ("Nespresso", "Vertuo Next", "caffettiere", 149), ("Bialetti", "Moka Express", "caffettiere", 29),
    ("Philips", "Airfryer XXL", "friggitrici", 199), ("Ninja", "Foodi Dual", "friggitrici", 179),
    ("KitchenAid", "Artisan", "robot da cucina", 599), ("Bosch", "MaxoMixx", "frullatori", 99),
    ("Moulinex", "Easy Soup", "frullatori", 79), ("Whirlpool", "FreshCare 8kg", "lavatrici", 499),
    ("Samsung", "Bespoke 9kg", "lavatrici", 649), ("Candy", "Smart Pro", "lavatrici", 379),
    ("Philips", "Serie 7000", "ferri da stiro", 129), ("Imetec", "Zerocalc", "ferri da stiro", 59),
    ("Xiaomi", "Smart Lamp 2", "smart home", 49), ("Philips", "Hue Starter Kit", "smart home", 179),
    ("Google", "Nest Hub", "smart home", 99), ("Amazon", "Echo Dot 5", "smart home", 59),
    ("IKEA", "Markus", "arredamento", 199), ("IKEA", "Billy", "arredamento", 79),
    ("Emma", "Original Materasso", "materassi", 449), ("Eve", "Hybrid Materasso", "materassi", 599),
    ("Foppapedretti", "Sedia Ergonomica", "arredamento", 159), ("Tefal", "Ingenio Set", "pentole", 129),
    ("Lagostina", "Pentola a Pressione", "pentole", 99), ("Smeg", "Tostapane 50's", "tostapane", 169),
    ("Russell Hobbs", "Bollitore", "bollitori", 39), ("Braun", "MultiQuick 9", "frullatori", 119),
]
HOME_VARIANTS = ["", "Pro", "Edizione 2025", "Compact"]
make_mix(
    110, "casa", HOME_MODELS, HOME_VARIANTS, bg="1a2e22",
    sources=["MediaWorld", "Amazon", "IKEA", "Unieuro", "Leroy Merlin"],
    sizes_fn=lambda sub: [],
    desc_fn=lambda b, m, sub, v: f"{b} {m}: {sub} efficiente e affidabile, pensato per semplificare la vita di casa.",
)

# --- 4d) SPORT — 70 ---
SPORT_MODELS = [
    ("Decathlon", "Domyos Tappetino", "fitness", 39), ("Adidas", "Pallone Champions", "calcio", 49),
    ("Nike", "Pallone Academy", "calcio", 29), ("Wilson", "Pro Staff Racchetta", "tennis", 199),
    ("Babolat", "Pure Drive", "tennis", 219), ("Technogym", "Manubri 20kg", "fitness", 149),
    ("Trek", "Marlin 5 MTB", "ciclismo", 599), ("Btwin", "Riverside 120", "ciclismo", 329),
    ("Garmin", "Edge 540 GPS", "ciclismo", 349), ("Salomon", "Zaino Trail 12", "trekking", 89),
    ("The North Face", "Borraccia Termica", "trekking", 35), ("Reebok", "Corda Salto", "fitness", 19),
    ("Decathlon", "Kettlebell 12kg", "fitness", 29), ("Speedo", "Occhialini Nuoto", "nuoto", 25),
    ("Arena", "Costume Pro", "nuoto", 49), ("Domyos", "Panca Pieghevole", "fitness", 99),
    ("Yamaha", "Tapis Roulant T100", "fitness", 699), ("Quechua", "Tenda 2 Posti", "campeggio", 79),
    ("Forclaz", "Sacco a Pelo", "campeggio", 59), ("Kipsta", "Parastinchi", "calcio", 19),
    ("Head", "Racchetta Padel", "padel", 129), ("Joma", "Scarpini Calcetto", "calcio", 69),
]
SPORT_VARIANTS = ["", "Pro", "Edizione 2025", "Performance"]
make_mix(
    70, "sport", SPORT_MODELS, SPORT_VARIANTS, bg="2e2a1a",
    sources=["Decathlon", "Amazon", "Cisalfa Sport", "Sportit", "Maxi Sport"],
    sizes_fn=lambda sub: [],
    desc_fn=lambda b, m, sub, v: f"{b} {m}: attrezzatura {sub} per allenarti al meglio, resistente e performante.",
)

# --- 4e) ACCESSORI — 60 ---
ACC_MODELS = [
    ("Eastpak", "Padded Pak'r", "zaini", 49), ("Fjällräven", "Kånken", "zaini", 99),
    ("Samsonite", "Spectrolite Trolley", "valigie", 199), ("American Tourister", "Bon Air", "valigie", 89),
    ("Michael Kors", "Borsa Jet Set", "borse", 249), ("Furla", "Metropolis", "borse", 299),
    ("Casio", "G-Shock GA-2100", "orologi", 119), ("Fossil", "Gen 6", "orologi", 259),
    ("Daniel Wellington", "Classic", "orologi", 179), ("Tommy Hilfiger", "Portafoglio Pelle", "portafogli", 59),
    ("Calvin Klein", "Cintura Reversibile", "cinture", 69), ("Ray-Ban", "Astuccio Premium", "accessori", 29),
    ("The North Face", "Berretto Logo", "cappelli", 29), ("New Era", "Cappellino Yankees", "cappelli", 39),
    ("Gucci", "Sciarpa Lana GG", "sciarpe", 320), ("Carpisa", "Trolley Cabina", "valigie", 69),
    ("Piquadro", "Borsa Lavoro", "borse", 279), ("Swatch", "Gent Original", "orologi", 79),
    ("Herschel", "Little America", "zaini", 109), ("Nike", "Marsupio Heritage", "borse", 29),
]
ACC_VARIANTS = ["", "Edizione Limitata", "Premium"]
make_mix(
    60, "accessori", ACC_MODELS, ACC_VARIANTS, bg="2e1a1a",
    sources=["Zalando", "Amazon", "Coin", "Farfetch", "About You"],
    sizes_fn=lambda sub: [],
    desc_fn=lambda b, m, sub, v: f"{b} {m}: {sub} dal design ricercato, materiali di qualità e finiture curate.",
)

# --- 4f) BELLEZZA — 30 ---
BEAUTY_MODELS = [
    ("Dior", "Sauvage EDP", "profumi", 109), ("Chanel", "Bleu de Chanel", "profumi", 119),
    ("Armani", "Acqua di Giò", "profumi", 99), ("Yves Saint Laurent", "Libre", "profumi", 115),
    ("Lancôme", "La Vie Est Belle", "profumi", 105), ("Paco Rabanne", "1 Million", "profumi", 89),
    ("L'Oréal", "Revitalift Siero", "skincare", 29), ("CeraVe", "Crema Idratante", "skincare", 19),
    ("The Ordinary", "Niacinamide 10%", "skincare", 12), ("Estée Lauder", "Advanced Night Repair", "skincare", 89),
    ("Maybelline", "Sky High Mascara", "makeup", 15), ("MAC", "Rossetto Ruby Woo", "makeup", 25),
    ("Philips", "OneBlade Pro", "cura persona", 79), ("Braun", "Series 7 Rasoio", "cura persona", 199),
    ("Dyson", "Supersonic Phon", "cura persona", 399),
]
BEAUTY_VARIANTS = ["", "100ml", "Edizione Speciale"]
make_mix(
    30, "bellezza", BEAUTY_MODELS, BEAUTY_VARIANTS, bg="2e1a26",
    sources=["Sephora", "Douglas", "Amazon", "Tigotà", "Marionnaud"],
    sizes_fn=lambda sub: [],
    desc_fn=lambda b, m, sub, v: f"{b} {m}: {sub} dal risultato professionale, una coccola di qualità per te.",
)


# ──────────────────────────────────────────────────────────────
# SCRITTURA + REPORT
# ──────────────────────────────────────────────────────────────

def main():
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False, indent=2)

    from collections import Counter
    cats = Counter(p["category"] for p in products)
    cars = [p for p in products if p["category"] == "macchine"]
    max_car = max(p["price"] for p in cars) if cars else 0

    print(f"[OK] Scritti {len(products)} prodotti in {OUT_PATH.name}")
    print("  Distribuzione per categoria:")
    for cat, n in sorted(cats.items(), key=lambda x: -x[1]):
        print(f"    {cat:14s} {n}")
    print(f"  Prezzo auto massimo: {max_car:.2f} EUR (limite 80.000)")
    assert max_car < 80000, "ERRORE: esiste un'auto sopra gli 80.000 euro"
    assert len(products) == 1000, f"ERRORE: {len(products)} prodotti invece di 1000"
    print("[OK] Validazione superata.")


if __name__ == "__main__":
    main()
