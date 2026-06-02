"""
Merchant API client — router multi-sorgente.

Priorità:
  1. RapidAPI Real-Time Product Search  (se RAPIDAPI_KEY è configurata)
  2. DummyJSON                          (fallback gratuito, 100 prodotti)
  3. products.json locale               (fallback offline)
"""
import json
import requests
from pathlib import Path
from typing import List, Optional

from models.schemas import Product
from config.settings import get_settings

settings = get_settings()
ROOT_DIR = Path(__file__).parent.parent

_product_cache: Optional[List[Product]] = None


# ─── DummyJSON helpers ─────────────────────────────────────────

def _map_dummyjson(raw: dict) -> Product:
    reviews_raw = raw.get("reviews", [])
    review_count = len(reviews_raw) if isinstance(reviews_raw, list) else int(reviews_raw or 0)
    return Product(
        id=str(raw["id"]),
        name=raw.get("title", "Unknown Product"),
        category=raw.get("category", "general"),
        subcategory=raw.get("category", "general"),
        price=float(raw.get("price", 0.0)),
        currency="usd",
        brand=raw.get("brand") or "Generic",
        tags=raw.get("tags") or [],
        sizes=[],
        colors=[],
        rating=float(raw.get("rating", 0.0)),
        reviews=review_count,
        stock=int(raw.get("stock", 0)),
        description=raw.get("description", ""),
        image_url=raw.get("thumbnail") or "",
        source="DummyJSON API",
    )


def _fetch_dummyjson_all() -> List[Product]:
    # DummyJSON has 194 products — fetch all of them
    resp = requests.get(
        f"{settings.merchant_api_url}/products",
        params={"limit": 200, "skip": 0},
        timeout=settings.merchant_api_timeout,
    )
    resp.raise_for_status()
    return [_map_dummyjson(p) for p in resp.json().get("products", [])]


def _fetch_dummyjson_search(query: str) -> List[Product]:
    resp = requests.get(
        f"{settings.merchant_api_url}/products/search",
        params={"q": query, "limit": 100},
        timeout=settings.merchant_api_timeout,
    )
    resp.raise_for_status()
    return [_map_dummyjson(p) for p in resp.json().get("products", [])]


def _load_fallback() -> List[Product]:
    path = Path(settings.catalog_path)
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [Product(**p) for p in json.load(f)]


# ─── Public API ────────────────────────────────────────────────

def get_all_products(force_refresh: bool = False) -> List[Product]:
    """
    Fetch the base product catalog.

    Priorità:
      0. Catalogo locale curato (products.json) — se USE_LOCAL_CATALOG è attivo
      1. RapidAPI (se RAPIDAPI_KEY è configurata)
      2. DummyJSON
      3. products.json locale (fallback offline)
    """
    from integrations.rapidapi_client import is_configured as rapidapi_ok, search_products as rapidapi_search

    global _product_cache
    if _product_cache is not None and not force_refresh:
        return _product_cache

    # 0. Catalogo locale curato come sorgente primaria (1000 prodotti)
    if settings.use_local_catalog:
        local = _load_fallback()
        if local:
            _product_cache = local
            return _product_cache

    # 1. RapidAPI — search with a broad generic query to populate base catalog
    if rapidapi_ok():
        try:
            products = rapidapi_search("popular products electronics fashion", limit=20)
            if products:
                _product_cache = products
                return _product_cache
        except RuntimeError:
            pass

    # 2. DummyJSON
    try:
        products = _fetch_dummyjson_all()
        _product_cache = products
        return _product_cache
    except (requests.RequestException, KeyError, ValueError):
        pass

    # 3. Local JSON fallback
    fallback = _load_fallback()
    _product_cache = fallback
    return fallback


def search_products_remote(query: str) -> List[Product]:
    """
    Keyword-based product search.
    Uses RapidAPI if key is configured, otherwise DummyJSON search endpoint.
    """
    from integrations.rapidapi_client import is_configured as rapidapi_ok, search_products as rapidapi_search

    # 0. Catalogo locale: lo scoring full-text è gestito da search_and_rank,
    #    quindi restituiamo l'intero catalogo locale e lasciamo che venga rankato.
    if settings.use_local_catalog:
        return get_all_products()

    # 1. RapidAPI
    if rapidapi_ok():
        try:
            results = rapidapi_search(query, limit=20)
            if results:
                return results
        except RuntimeError:
            pass

    # 2. DummyJSON search
    try:
        return _fetch_dummyjson_search(query)
    except (requests.RequestException, KeyError, ValueError):
        return get_all_products()


def get_api_status() -> dict:
    """Unified API status check for the UI status bar."""
    from integrations.rapidapi_client import is_configured as rapidapi_ok
    from integrations.rapidapi_client import get_api_status as rapidapi_status

    # Catalogo locale curato: sorgente primaria, sempre "online"
    if settings.use_local_catalog:
        catalog = get_all_products()
        if catalog:
            return {"online": True, "source": "Catalogo Locale Curato", "products": len(catalog)}

    if rapidapi_ok():
        return rapidapi_status()

    # DummyJSON status
    try:
        resp = requests.get(
            f"{settings.merchant_api_url}/products",
            params={"limit": 1},
            timeout=3,
        )
        resp.raise_for_status()
        return {"online": True, "source": "DummyJSON API", "products": 100}
    except requests.RequestException:
        return {"online": False, "source": "Local Catalog (offline fallback)", "products": len(_load_fallback())}
