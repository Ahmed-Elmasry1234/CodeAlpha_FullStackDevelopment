from decimal import Decimal

from django.core.management.base import BaseCommand

from shop.models import Product

PRODUCTS = [  # slug, name, category, price, stock, summary, description
    (
        "ruled-notebook",
        "Ruled notebook",
        "Stationery",
        "60",
        40,
        "A5 notebook with ruled pages.",
        "A hard cover notebook with 160 ruled pages, a ribbon marker and an elastic band.",
    ),
    (
        "pencil-set",
        "Pencil set",
        "Stationery",
        "45",
        35,
        "Six pencils in different grades.",
        "Six wooden pencils from hard to soft, useful for notes and sketches.",
    ),
    (
        "desk-lamp",
        "Desk lamp",
        "Desk",
        "420",
        8,
        "Adjustable lamp for late study.",
        "A metal desk lamp with an adjustable arm and a warm LED bulb.",
    ),
    (
        "coffee-mug",
        "Coffee mug",
        "Desk",
        "90",
        25,
        "Ceramic mug, 350 ml.",
        "A glazed ceramic mug with a wide handle. Holds 350 ml.",
    ),
    (
        "plant-pot",
        "Desk plant pot",
        "Desk",
        "130",
        3,
        "Small pot for a desk plant.",
        "A clay pot with a saucer. The plant is not included.",
    ),
    (
        "backpack",
        "Study backpack",
        "Bags",
        "650",
        12,
        "Fits a 15 inch laptop.",
        "A water resistant backpack with a padded laptop pocket and two side pockets.",
    ),
    (
        "water-bottle",
        "Water bottle",
        "Bags",
        "180",
        20,
        "Steel bottle, 750 ml.",
        "A single wall steel bottle with a screw cap. Holds 750 ml.",
    ),
    (
        "headphones",
        "Headphones",
        "Tech",
        "800",
        0,
        "Over-ear wired headphones.",
        "Wired over-ear headphones with soft pads and a 1.5 m cable.",
    ),
]


class Command(BaseCommand):
    help = "Add the demo products (safe to run again)."

    def handle(self, *args, **options):
        added = 0
        for slug, name, category, price, stock, summary, description in PRODUCTS:
            _, new = Product.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "category": category,
                    "price": Decimal(price),
                    "stock": stock,
                    "summary": summary,
                    "description": description,
                    "image": f"{slug}.svg",
                },
            )
            added += new
        self.stdout.write(f"Added {added} demo products.")
