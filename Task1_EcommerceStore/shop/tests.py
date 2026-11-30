import uuid
from decimal import Decimal
from io import StringIO
from threading import Thread

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from . import services
from .models import Order, Product

User = get_user_model()
PASSWORD = "test-only-Passw0rd!x"
DETAILS = {"full_name": "Test Buyer", "phone": "0100 000 0000", "address": "1 Test Street", "city": "Suez"}


class Base(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=StringIO())
        self.user = User.objects.create_user("buyer", password=PASSWORD)
        self.mug = Product.objects.get(slug="coffee-mug")
        self.pot = Product.objects.get(slug="plant-pot")  # 3 in stock

    def change(self, product, action="add", quantity=1, **extra):
        url = reverse("cart-change", args=[product.pk, action])
        return self.client.post(url, {"quantity": quantity}, **extra)

    def stock(self, product):
        product.refresh_from_db()
        return product.stock

    def checkout(self, key=None, **changes):
        return self.client.post("/checkout/", {**DETAILS, "checkout_key": key or uuid.uuid4(), **changes})


class CatalogueTests(Base):
    def test_list_search_and_filter(self):
        self.assertContains(self.client.get("/"), "Coffee mug")
        found = self.client.get("/?q=lamp")
        self.assertEqual([p.slug for p in found.context["products"]], ["desk-lamp"])
        bags = self.client.get("/?category=Bags")
        self.assertEqual(len(bags.context["products"]), 2)
        self.assertContains(self.client.get("/?q=zzz"), "No products match")

    def test_detail_page_and_hidden_product(self):
        self.assertContains(self.client.get(self.mug.get_absolute_url()), "350 ml")
        Product.objects.filter(pk=self.mug.pk).update(active=False)
        self.assertEqual(self.client.get(self.mug.get_absolute_url()).status_code, 404)

    def test_every_product_has_its_picture(self):
        from django.contrib.staticfiles import finders

        for product in Product.objects.all():
            self.assertIsNotNone(finders.find(f"shop/products/{product.image}"), product.image)


class CartTests(Base):
    def test_add_update_remove(self):
        data = self.change(self.mug, quantity=2, headers={"accept": "application/json"}).json()
        self.assertEqual((data["ok"], data["count"]), (True, 2))
        self.change(self.mug)
        self.assertEqual(self.client.get("/cart/").context["total"], Decimal("270.00"))
        self.change(self.mug, "set", 1)
        self.assertEqual(self.client.session["cart"], {str(self.mug.pk): 1})
        self.change(self.mug, "remove")
        self.assertEqual(self.client.session["cart"], {})

    def test_stock_limit_and_sold_out(self):
        data = self.change(self.pot, quantity=10, headers={"accept": "application/json"}).json()
        self.assertEqual((data["ok"], data["count"]), (False, 3))
        sold_out = Product.objects.get(slug="headphones")
        self.change(sold_out)
        self.assertNotIn(str(sold_out.pk), self.client.session["cart"])

    def test_bad_input_and_get_requests(self):
        for quantity in ("abc", "-4", "0", "1.5"):
            self.change(self.mug, quantity=quantity)
        self.assertEqual(self.client.session.get("cart", {}), {})
        self.assertEqual(self.client.get(f"/cart/{self.mug.pk}/add/").status_code, 405)

    def test_next_cannot_leave_the_site(self):
        url = reverse("cart-change", args=[self.mug.pk, "add"])
        response = self.client.post(url, {"next": "https://evil.example/"})
        self.assertEqual(response["Location"], "/cart/")

    def test_csrf_token_is_required(self):
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post(f"/cart/{self.mug.pk}/add/").status_code, 403)


class AccountTests(Base):
    def test_register_keeps_the_cart_and_returns_to_checkout(self):
        self.change(self.mug)
        self.assertRedirects(self.client.get("/checkout/"), "/accounts/login/?next=/checkout/")
        response = self.client.post(
            "/accounts/register/",
            {"username": "newbie", "password1": PASSWORD, "password2": PASSWORD, "next": "/checkout/"},
        )
        self.assertRedirects(response, "/checkout/")

    def test_weak_password_is_refused(self):
        response = self.client.post(
            "/accounts/register/", {"username": "weak", "password1": "1234", "password2": "1234"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="weak").exists())

    def test_login_and_logout(self):
        self.change(self.mug)
        response = self.client.post("/accounts/login/", {"username": "buyer", "password": PASSWORD})
        self.assertRedirects(response, "/")
        self.assertEqual(self.client.session["cart"], {str(self.mug.pk): 1})
        self.assertRedirects(self.client.post("/accounts/logout/"), "/")
        self.assertEqual(self.client.get("/orders/").status_code, 302)


class OrderTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_order_takes_stock_and_empties_cart(self):
        self.change(self.mug, quantity=2)
        self.change(self.pot)
        response = self.checkout()
        order = Order.objects.get()
        self.assertRedirects(response, f"/orders/{order.pk}/")
        self.assertEqual(order.total, Decimal("310.00"))
        self.assertEqual((self.stock(self.mug), self.stock(self.pot)), (23, 2))
        self.assertEqual(self.client.session["cart"], {})
        Product.objects.filter(pk=self.mug.pk).update(price=Decimal("999"))
        self.assertContains(self.client.get(f"/orders/{order.pk}/"), "180.00 EGP")

    def test_same_form_sent_twice_makes_one_order(self):
        key = uuid.uuid4()
        self.change(self.mug)
        self.checkout(key)
        self.change(self.mug)
        self.checkout(key)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(self.stock(self.mug), 24)

    def test_stock_that_ran_out_stops_the_order(self):
        self.change(self.pot, quantity=3)
        Product.objects.filter(pk=self.pot.pk).update(stock=1)
        self.assertContains(self.client.get("/cart/"), "Only 1 left")
        self.assertRedirects(self.checkout(), "/cart/")
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(self.stock(self.pot), 1)

    def test_form_errors_and_empty_cart(self):
        self.assertRedirects(self.client.get("/checkout/"), "/cart/")
        self.change(self.mug)
        response = self.checkout(phone="call me", city="")
        self.assertEqual(set(response.context["form"].errors), {"phone", "city"})
        self.assertEqual(Order.objects.count(), 0)

    def test_cancel_returns_stock_once(self):
        self.change(self.pot, quantity=2)
        self.checkout()
        order = Order.objects.get()
        self.client.post(f"/orders/{order.pk}/cancel/")
        self.client.post(f"/orders/{order.pk}/cancel/")
        order.refresh_from_db()
        self.assertEqual((order.status, self.stock(self.pot)), ("cancelled", 3))

    def test_shipped_order_cannot_be_cancelled(self):
        self.change(self.mug)
        self.checkout()
        order = Order.objects.get()
        services.move_order(order.pk, "shipped")
        self.client.post(f"/orders/{order.pk}/cancel/")
        order.refresh_from_db()
        self.assertEqual(order.status, "shipped")

    def test_other_users_cannot_see_my_order(self):
        self.change(self.mug)
        self.checkout()
        order = Order.objects.get()
        self.client.force_login(User.objects.create_user("other", password=PASSWORD))
        self.assertEqual(self.client.get(f"/orders/{order.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/orders/{order.pk}/cancel/").status_code, 404)
        self.assertEqual(list(self.client.get("/orders/").context["orders"]), [])

    def test_admin_actions(self):
        self.change(self.pot)
        self.checkout()
        order = Order.objects.get()
        self.client.force_login(User.objects.create_superuser("boss", password=PASSWORD))
        for url in ("/admin/shop/product/", "/admin/shop/order/", f"/admin/shop/order/{order.pk}/change/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.client.post("/admin/shop/order/", {"action": "make_cancelled", "_selected_action": [order.pk]})
        order.refresh_from_db()
        self.assertEqual((order.status, self.stock(self.pot)), ("cancelled", 3))


class SameTimeTests(TransactionTestCase):
    def test_last_items_are_sold_once(self):
        call_command("seed_demo", stdout=StringIO())
        pot = Product.objects.get(slug="plant-pot")  # 3 in stock
        users = [User.objects.create_user(f"u{i}") for i in range(8)]
        results = []

        def buy(user):
            try:
                services.place_order(user, {str(pot.pk): 1}, uuid.uuid4(), DETAILS)
                results.append("ok")
            except Exception as problem:  # recorded and checked below
                results.append(type(problem).__name__)
            finally:
                connection.close()

        threads = [Thread(target=buy, args=[user]) for user in users]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        pot.refresh_from_db()
        self.assertEqual((results.count("ok"), results.count("RuleBroken"), pot.stock), (3, 5, 0), results)
