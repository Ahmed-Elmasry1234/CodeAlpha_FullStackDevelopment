import uuid

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import services
from .cart import MAX_PER_PRODUCT, Cart
from .forms import CheckoutForm
from .models import Order, Product


def product_list(request):
    products = Product.objects.filter(active=True)
    categories = sorted(set(products.values_list("category", flat=True)))
    category = request.GET.get("category", "")
    query = request.GET.get("q", "").strip()[:60]
    if category:
        products = products.filter(category=category)
    if query:
        products = products.filter(Q(name__icontains=query) | Q(summary__icontains=query))
    return render(
        request,
        "shop/product_list.html",
        {"products": products, "categories": categories, "category": category, "query": query},
    )


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, active=True)
    in_cart = Cart(request.session).quantity(product)
    return render(
        request,
        "shop/product_detail.html",
        {"product": product, "in_cart": in_cart, "limit": min(product.stock, MAX_PER_PRODUCT)},
    )


def _quantity(request, default):
    try:
        return min(max(int(request.POST.get("quantity", default)), 0), 1000)
    except ValueError:
        return None


def _wants_json(request):
    return request.headers.get("Accept", "").startswith("application/json")


def _back(request, fallback):
    target = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return redirect(target)
    return redirect(fallback)


@require_POST
def cart_change(request, product_id, action):
    """Add to, set, or remove one product in the cart."""
    product = get_object_or_404(Product, pk=product_id, active=True)
    cart = Cart(request.session)
    quantity = 0 if action == "remove" else _quantity(request, 1)
    if quantity is None or (action == "add" and quantity < 1):
        ok, text = False, "Enter a quantity as a whole number."
    else:
        wanted = cart.quantity(product) + quantity if action == "add" else quantity
        stored = cart.set(product, wanted)
        ok = stored == wanted
        if ok:
            text = f"{product.name}: {stored} in your cart." if stored else f"{product.name} removed."
        elif not product.stock:
            text = f"{product.name} is sold out."
        else:
            text = f"You can have {stored} of {product.name}. That is the most available per order."
    if _wants_json(request):
        return JsonResponse({"ok": ok, "message": text, "count": cart.count()})
    (messages.success if ok else messages.warning)(request, text)
    return _back(request, "cart")


def cart_page(request):
    cart = Cart(request.session)
    rows = cart.lines()
    return render(
        request,
        "shop/cart.html",
        {"rows": rows, "total": cart.total(rows), "blocked": any(row["short"] for row in rows)},
    )


@login_required
def checkout(request):
    cart = Cart(request.session)
    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            details = dict(form.cleaned_data)
            key = details.pop("checkout_key")
            try:
                order = services.place_order(request.user, cart.items, key, details)
            except services.RuleBroken as problem:
                messages.warning(request, str(problem))
                return redirect("cart")
            cart.clear()
            messages.success(request, f"Order {order.pk} is placed.")
            return redirect("order", pk=order.pk)
    else:
        previous = request.user.orders.first()
        initial = {"checkout_key": uuid.uuid4()}
        if previous:
            initial |= {name: getattr(previous, name) for name in CheckoutForm.Meta.fields}
        form = CheckoutForm(initial=initial)
    rows = cart.lines()
    if not rows:
        return redirect("cart")
    return render(request, "shop/checkout.html", {"form": form, "rows": rows, "total": cart.total(rows)})


@login_required
def order_list(request):
    return render(request, "shop/orders.html", {"orders": request.user.orders.prefetch_related("items")})


@login_required
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    return render(request, "shop/order_detail.html", {"order": order})


@login_required
@require_POST
def order_cancel(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    try:
        services.move_order(order.pk, "cancelled")
        messages.success(request, f"Order {order.pk} is cancelled.")
    except services.RuleBroken as problem:
        messages.warning(request, str(problem))
    return redirect("order", pk=order.pk)


def register(request):
    if request.user.is_authenticated:
        return redirect("products")
    target = request.POST.get("next") or request.GET.get("next", "")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        messages.success(request, "Your account is ready.")
        return _back(request, "products")
    return render(request, "registration/register.html", {"form": form, "next": target})
