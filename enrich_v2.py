"""
enrich_v2.py — Costruisce products_v2.json con FOTO REALI dei prodotti per le
categorie scelte (default: scarpe + occhiali), via RapidAPI Real-Time Product Search.

Filosofia "V1 intatta, V2 separata":
  • LEGGE da products.json (V1) ma NON la modifica mai.
  • SCRIVE su products_v2.json (V2): copia di V1 in cui solo le categorie target
    ricevono la foto reale del modello; tutto il resto resta com'è (LoremFlickr).
  • Dedup per modello (2 colorway = 1 chiamata) → scarpe ~59 + occhiali ~30 = ~89,
    sotto il tetto gratuito di 100/mese.
  • Ripristinabile: cache su disco (image_cache.json). Tetto chiamate per esecuzione.
  • Sicuro: se l'API non trova nulla per un modello, quel prodotto tiene l'immagine
    attuale (nessun buco). L'app NON usa l'API a runtime.

Uso:
  python enrich_v2.py                          # scarpe + occhiali, max 95 chiamate
  python enrich_v2.py --categories scarpe      # solo una categoria
  python enrich_v2.py --max-calls 50           # tetto chiamate per questa esecuzione
  python enrich_v2.py --rebuild                # ricrea V2 da V1 da zero
"""
import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

V1 = ROOT / "products.json"
V2 = ROOT / "products_v2.json"
CACHE = ROOT / "image_cache.json"

TARGET_CATEGORIES = ["scarpe", "occhiali"]


def clean_query(product: dict) -> str:
    """Query pulita marca+modello: toglie la variante dopo ' — ' (colorway/lenti)."""
    return product["name"].split(" — ")[0].strip()


def main():
    ap = argparse.ArgumentParser(description="Crea products_v2.json con foto reali (V1 resta intatta).")
    ap.add_argument("--categories", nargs="+", default=TARGET_CATEGORIES,
                    help="Categorie da arricchire (default: scarpe occhiali).")
    ap.add_argument("--max-calls", type=int, default=95, help="Max chiamate API per esecuzione.")
    ap.add_argument("--delay", type=float, default=1.0, help="Pausa (s) tra le chiamate.")
    ap.add_argument("--rebuild", action="store_true", help="Ricrea V2 da V1 da zero.")
    args = ap.parse_args()

    from integrations.rapidapi_client import search_products, is_configured
    if not is_configured():
        print("ERRORE: RAPIDAPI_KEY non configurata in .env.")
        print("Aggiungi la chiave (RAPIDAPI_KEY=...) e rilancia.")
        sys.exit(1)

    if not V1.exists():
        print("ERRORE: products.json (V1) assente. Esegui prima generate_catalog.py.")
        sys.exit(1)

    v1 = json.loads(V1.read_text(encoding="utf-8"))

    # V2 = copia di V1 (così le categorie non target tengono le immagini attuali).
    if args.rebuild or not V2.exists():
        products = json.loads(json.dumps(v1))  # deep copy
        print(f"[init] products_v2.json creato da V1 ({len(products)} prodotti)")
    else:
        products = json.loads(V2.read_text(encoding="utf-8"))

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}

    # Raggruppa per modello (dedup) solo le categorie target
    groups: dict[str, list] = defaultdict(list)
    for p in products:
        if p["category"] in args.categories:
            groups[clean_query(p)].append(p)

    queries = sorted(groups.keys())
    print(f"[plan] {len(queries)} modelli da arricchire in {args.categories}")

    calls = 0
    enriched = 0
    skipped = 0
    for q in queries:
        if q not in cache:
            if calls >= args.max_calls:
                skipped += 1
                continue
            try:
                results = search_products(q, limit=3)
                url = next((r.image_url for r in results if r.image_url), "")
            except RuntimeError as e:
                print(f"  [skip] {q}: {e}")
                url = ""
            calls += 1
            cache[q] = url
            CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  [{calls:>3}] {q[:46]:46s} -> {'OK' if url else 'nessun risultato'}")
            time.sleep(args.delay)

        url = cache.get(q) or ""
        if url:
            for p in groups[q]:
                p["image_url"] = url
                enriched += 1

    V2.write_text(json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8")

    total = sum(len(v) for v in groups.values())
    print()
    print(f"[OK] products_v2.json salvato (V1 intatta).")
    print(f"     Chiamate API: {calls} | modelli: {len(queries)} | prodotti con foto reale: {enriched}/{total}")
    if skipped:
        print(f"     {skipped} modelli oltre il tetto {args.max_calls}: rilancia per continuare (cache attiva).")
    print(f"     Avvia la V2 con avvia_app_V2.bat  →  http://127.0.0.1:8502")


if __name__ == "__main__":
    main()
