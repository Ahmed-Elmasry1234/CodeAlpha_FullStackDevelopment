"""Order processing."""

from django.db import transaction
from django.db.models import F

from .models import Order, OrderItem, Product

NEXT_STATUS = {
    "placed": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


class RuleBroken(Exception):
    """The action is not allowed; the message explains why."""


@transaction.atomic
def place_order(user, quantities, checkout_key, details):
    """Create one order from {product id: quantity} and take the items from stock."""
    existing = Order.objects.filter(checkout_key=checkout_key).first()
    if existing:
        if existing.user_id != user.pk:
            raise RuleBroken("Please open the checkout page again.")
        return existing
    if not quantities:
        raise RuleBroken("Your cart is empty.")

    wanted = {int(key): quantity for key, quantity in quantities.items()}
    products = Product.objects.select_for_update().filter(active=True).in_bulk(wanted)
    for product_id, quantity in wanted.items():
        product = products.get(product_id)
        if product is None:
            raise RuleBroken("A product in your cart is no longer sold. Check your cart.")
        if quantity > product.stock:
            raise RuleBroken(f"Only {product.stock} of {product.name} left. Change the quantity.")

    order = Order.objects.create(user=user, checkout_key=checkout_key, **details)
    items = [
        OrderItem(
            order=order, product=products[i], name=products[i].name, price=products[i].price, quantity=q
        )
        for i, q in wanted.items()
    ]
    OrderItem.objects.bulk_create(items)
    for item in items:
        Product.objects.filter(pk=item.product_id).update(stock=F("stock") - item.quantity)
    order.total = sum(item.subtotal for item in items)
    order.save(update_fields=["total"])
    return order


@transaction.atomic
def move_order(order_id, new_status):
    order = Order.objects.select_for_update().get(pk=order_id)
    if new_status not in NEXT_STATUS[order.status]:
        raise RuleBroken(f"An order that is {order.status} cannot become {new_status}.")
    if new_status == "cancelled":
        for item in order.items.all():
            Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
    order.status = new_status
    order.save(update_fields=["status"])
    return order
