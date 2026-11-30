"""The shopping cart is kept in the visitor's session as {product id: quantity}."""

from decimal import Decimal

from .models import Product

MAX_PER_PRODUCT = 20
SESSION_KEY = "cart"


class Cart:
    def __init__(self, session):
        self.session = session
        self.items = dict(session.get(SESSION_KEY, {}))

    def save(self):
        self.session[SESSION_KEY] = self.items

    def quantity(self, product):
        return self.items.get(str(product.pk), 0)

    def set(self, product, quantity):
        """Store a quantity within the limits and return what was stored."""
        quantity = max(0, min(quantity, product.stock, MAX_PER_PRODUCT))
        if quantity:
            self.items[str(product.pk)] = quantity
        else:
            self.items.pop(str(product.pk), None)
        self.save()
        return quantity

    def clear(self):
        self.items = {}
        self.save()

    def lines(self):
        """Cart rows with current prices. Removed products are dropped."""
        products = Product.objects.filter(active=True).in_bulk([int(key) for key in self.items])
        stale = [key for key in self.items if int(key) not in products]
        if stale:
            for key in stale:
                del self.items[key]
            self.save()
        rows = []
        for key, quantity in self.items.items():
            product = products[int(key)]
            rows.append(
                {
                    "product": product,
                    "quantity": quantity,
                    "subtotal": product.price * quantity,
                    "short": quantity > product.stock,
                }
            )
        return rows

    @staticmethod
    def total(rows):
        return sum((row["subtotal"] for row in rows), Decimal("0.00"))

    def count(self):
        return sum(self.items.values())


def context(request):
    """Show the number of items in the cart on every page."""
    return {"cart_count": Cart(request.session).count()}
