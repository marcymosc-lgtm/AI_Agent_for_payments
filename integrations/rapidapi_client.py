"""
RapidAPI — Real-Time Product Search (opzione 2: vari aggregatori).
Endpoint: real-time-product-search.p.rapidapi.com

Aggrega prodotti da Google Shopping, Amazon, eBay e altri merchant.
Richiede RAPIDAPI_KEY nel file .env.
Fallback automatico su DummyJSON se la chiave non è configurata.
"""
import hashlib
from typing import List, Optional
import requests

from models.schemas import Product
from config.settings import get_settings

settings = get_settings()

_RAPIDAPI_BASE = "https://real-time-product-search.p.rapidapi.com"
_search_cache: dict[str, List[Product]] = {}


def _make_headers() -> dict:
    return {
        "X-RapidAPI-Key": settings.rapidapi_key,
        "X-RapidAPI-Host": settings.rapidapi_host,
    }


def _parse_price(offer: dict, price_range: list) -> float:
    """Extract the best price from offer or typical_price_range."""
    raw = None
    if offer and offer.get("price"):
        raw = offer["price"]
    elif price_range and len(price_range) > 0:
        raw = price_range[0]
    if raw is None:
        return 0.0
    try:
        return float(str(raw).replace("$", "").replace(",", "").strip())
    except (ValueError, TypeError):
        return 0.0


def _map_product(raw: dict, query: str = "") -> Optional[Product]:
    try:
        product_id = raw.get("product_id") or raw.get("asin") or ""
        title = raw.get("product_title") or raw.get("title") or "Unknown"
        description = raw.get("product_description") or raw.get("description") or ""
        photos = raw.get("product_photos") or raw.get("images") or []
        image_url = photos[0] if photos else ""
        offer = raw.get("offer") or {}
        price_range = raw.get("typical_price_range") or []
        price = _parse_price(offer, price_range)

        # Try to get brand from attributes or store name
        attrs = raw.get("product_attributes") or {}
        brand = (
            attrs.get("Brand")
            or attrs.get("brand")
            or offer.get("store_name")
            or "N/A"
        )

        # Derive category from query if not available
        category = attrs.get("Category") or attrs.get("category") or query or "general"

        rating = float(raw.get("product_rating") or raw.get("rating") or 0.0)
        reviews = int(raw.get("product_num_reviews") or raw.get("reviews_count") or 0)
        in_stock = 1 if offer else 0

        # Stable deterministic id when product_id is missing
        if not product_id:
            product_id = hashlib.md5(title.encode()).hexdigest()[:12]

        tags = [w for w in query.lower().split() if len(w) > 2]

        return Product(
            id=product_id,
            name=title,
            category=category,
            subcategory=category,
            price=price,
            currency="usd",
            brand=brand,
            tags=tags,
            sizes=[],
            colors=[],
            rating=min(rating, 5.0),
            reviews=reviews,
            stock=in_stock,
            description=description[:600] if description else "",
            image_url=image_url,
            source="RapidAPI / Real-Time Product Search",
        )
    except Exception:
        return None


def search_products(query: str, limit: int = 20) -> List[Product]:
    """
    Search products via RapidAPI Real-Time Product Search.
    Results are cached per query to reduce API calls.
    """
    cache_key = f"{query.lower().strip()}:{limit}"
    if cache_key in _search_cache:
        return _search_cache[cache_key]

    try:
        resp = requests.get(
            f"{_RAPIDAPI_BASE}/search",
            headers=_make_headers(),
            params={
                "q": query,
                "country": "us",
                "language": "en",
                "limit": limit,
                "sort_by": "BEST_MATCH",
                "product_condition": "ANY",
            },
            timeout=settings.merchant_api_timeout,
        )
        resp.raise_for_status()
        data = resp.json()

        raw_products = (
            data.get("data", {}).get("products", [])
            or data.get("products", [])
            or []
        )

        products = [p for raw in raw_products if (p := _map_product(raw, query)) is not None]
        _search_cache[cache_key] = products
        return products

    except requests.RequestException as e:
        raise RuntimeError(f"RapidAPI error: {e}") from e


def is_configured() -> bool:
    """Returns True if a RapidAPI key is set and non-empty."""
    return bool(settings.rapidapi_key and settings.rapidapi_key.strip())


def get_api_status() -> dict:
    """Connectivity check for the status bar."""
    if not is_configured():
        return {"online": False, "source": "RapidAPI (no key)", "products": 0}
    try:
        resp = requests.get(
            f"{_RAPIDAPI_BASE}/search",
            headers=_make_headers(),
            params={"q": "phone", "country": "us", "language": "en", "limit": 1},
            timeout=4,
        )
        resp.raise_for_status()
        return {"online": True, "source": "RapidAPI / Real-Time Product Search", "products": "live"}
    except requests.RequestException:
        return {"online": False, "source": "RapidAPI (unreachable)", "products": 0}
