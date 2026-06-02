from typing import List, Optional
from models.schemas import Product, SearchFilters
from integrations.api_client import get_all_products, search_products_remote
from config.settings import get_settings

settings = get_settings()


def _score_product(product: Product, filters: SearchFilters) -> float:
    score = 0.0

    # Keyword score (40%) — match across name, desc, tags, brand, category
    if filters.keywords:
        searchable = " ".join([
            product.name.lower(),
            product.description.lower(),
            product.category.lower(),
            product.subcategory.lower(),
            product.brand.lower(),
            " ".join(product.tags).lower(),
        ])
        matched = sum(1 for kw in filters.keywords if kw.lower() in searchable)
        keyword_score = matched / len(filters.keywords)
    else:
        keyword_score = 0.5
    score += keyword_score * 0.40

    # Price filter (20%) — hard cutoff for both min and max
    if filters.max_price and product.price > filters.max_price:
        return 0.0
    if filters.min_price and product.price < filters.min_price:
        return 0.0
    score += 0.20

    # Brand match (15%)
    if filters.brand:
        score += 0.15 if filters.brand.lower() in product.brand.lower() else 0.0
    else:
        score += 0.075

    # Rating (15%) — normalized, hard cutoff if min_rating is set
    if filters.min_rating and product.rating < filters.min_rating:
        return 0.0
    rating_score = max(0.0, (product.rating - 1.0) / 4.0)
    score += rating_score * 0.15

    # Size (5%)
    if filters.size:
        score += 0.05 if any(filters.size.lower() in s.lower() for s in product.sizes) else 0.0
    else:
        score += 0.025

    # Color (5%)
    if filters.color:
        score += 0.05 if any(filters.color.lower() in c.lower() for c in product.colors) else 0.0
    else:
        score += 0.025

    return round(score, 4)


def search_and_rank(filters: SearchFilters, top_k: Optional[int] = None) -> List[Product]:
    if top_k is None:
        top_k = settings.top_k_results

    candidates = []

    if filters.keywords:
        # Try progressively shorter keyword queries until we get candidates
        for n in range(min(3, len(filters.keywords)), 0, -1):
            query = " ".join(filters.keywords[:n])
            candidates = search_products_remote(query)
            if len(candidates) >= 5:
                break

    # Always fall back to full catalog if search returned too few results
    if len(candidates) < 5:
        candidates = get_all_products()

    scored = []
    for product in candidates:
        s = _score_product(product, filters)
        if s > 0:
            scored.append(product.model_copy(update={"relevance_score": s}))

    scored.sort(key=lambda p: p.relevance_score, reverse=True)
    return scored[:top_k]
