# Desk Corner: Simple E-commerce Store

CodeAlpha Full Stack Development internship, Task 1.

An online store for study supplies, built with Django, HTML, CSS and JavaScript.

## Features
- Product list with search and categories
- Product details page
- Shopping cart that works before and after login
- Register, log in and log out
- Checkout, order history, order details and order cancel
- Stock control: an order cannot take more than the stock, and cancelling returns it
- Admin panel for products and order status

## Run
Python 3.12 or newer.

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver
```

- Store: http://127.0.0.1:8000/
- Admin panel: http://127.0.0.1:8000/admin/

## Test
```bash
python manage.py test
```

## Design notes
- Orders are saved in one transaction. A test makes 8 buyers order the last 3 items at the same time and checks that only 3 succeed.
- Each order keeps the product names and prices of the day.
- Sending the checkout form twice creates one order.
- Cart buttons use JavaScript to update without reloading, and still work without it.

## Limitations
A demo store: products are examples, payment is cash on delivery only, and nothing is delivered. Login attempts are not rate limited. Before public use set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`, and use a production server.

## Credits
Product drawings were made for this project. Font: Figtree (SIL Open Font License, see `shop/static/shop/fonts/`).
