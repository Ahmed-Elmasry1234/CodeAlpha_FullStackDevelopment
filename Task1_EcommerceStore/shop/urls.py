from django.urls import path, re_path

from . import views

urlpatterns = [
    path("", views.product_list, name="products"),
    path("products/<slug:slug>/", views.product_detail, name="product"),
    path("cart/", views.cart_page, name="cart"),
    re_path(r"^cart/(?P<product_id>\d+)/(?P<action>add|set|remove)/$", views.cart_change, name="cart-change"),
    path("checkout/", views.checkout, name="checkout"),
    path("orders/", views.order_list, name="orders"),
    path("orders/<int:pk>/", views.order_detail, name="order"),
    path("orders/<int:pk>/cancel/", views.order_cancel, name="order-cancel"),
    path("accounts/register/", views.register, name="register"),
]
