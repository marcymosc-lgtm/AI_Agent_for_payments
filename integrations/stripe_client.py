import stripe
from urllib.parse import urlencode
from models.schemas import Product
from config.settings import get_settings

settings = get_settings()
stripe.api_key = settings.stripe_secret_key


def create_checkout_session(product: Product) -> str:
    """Create a Stripe Checkout Session. Raises RuntimeError on failure."""
    try:
        base = settings.stripe_success_url
        sep = "&" if "?" in base else "?"
        success_url = base + sep + urlencode({"product_id": product.id})

        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[{
                "price_data": {
                    "currency": product.currency,
                    "product_data": {
                        "name": product.name,
                        "description": product.description[:500] if product.description else "",
                        "images": [product.image_url] if product.image_url else [],
                        "metadata": {
                            "product_id": product.id,
                            "brand": product.brand,
                            "source": product.source,
                        },
                    },
                    "unit_amount": int(product.price * 100),
                },
                "quantity": 1,
            }],
            mode="payment",
            success_url=success_url,
            cancel_url=settings.stripe_cancel_url,
            metadata={"product_id": product.id, "product_name": product.name},
        )
        return session.url
    except stripe.StripeError as e:
        raise RuntimeError(f"Stripe error: {e}") from e


def create_payment_intent(product: Product) -> dict:
    """Create a PaymentIntent for headless checkout integrations."""
    try:
        intent = stripe.PaymentIntent.create(
            amount=int(product.price * 100),
            currency=product.currency,
            metadata={
                "product_id": product.id,
                "product_name": product.name,
                "brand": product.brand,
            },
            description=f"Purchase: {product.name}",
        )
        return {
            "client_secret": intent.client_secret,
            "payment_intent_id": intent.id,
            "amount": product.price,
            "currency": product.currency.upper(),
        }
    except stripe.StripeError as e:
        raise RuntimeError(f"Stripe PaymentIntent error: {e}") from e
