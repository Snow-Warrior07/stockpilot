"""
Fill the database with realistic demo data.

    python -m app.seed

Safe to run again: it wipes and recreates the demo data.
"""
import random

from . import models, schemas, services
from .database import Base, SessionLocal, engine

STORES = [
    ("Koramangala Dark Store", "Bengaluru"),
    ("HSR Layout Dark Store", "Bengaluru"),
    ("Gurugram Sector 29", "Gurugram"),
]

# sku, name, category, price, reorder_level
PRODUCTS = [
    ("MILK-500", "Toned Milk 500ml", "Dairy", 27, 40),
    ("CURD-400", "Fresh Curd 400g", "Dairy", 35, 25),
    ("PANEER-200", "Paneer 200g", "Dairy", 90, 15),
    ("BREAD-WW", "Whole Wheat Bread", "Bakery", 50, 20),
    ("EGGS-6", "Farm Eggs (6 pack)", "Eggs & Meat", 60, 20),
    ("BANANA-1KG", "Banana 1kg", "Fruits & Vegetables", 55, 15),
    ("ONION-1KG", "Onion 1kg", "Fruits & Vegetables", 40, 30),
    ("TOMATO-500", "Tomato 500g", "Fruits & Vegetables", 30, 30),
    ("RICE-5KG", "Basmati Rice 5kg", "Staples", 520, 8),
    ("ATTA-5KG", "Whole Wheat Atta 5kg", "Staples", 260, 10),
    ("CHIPS-CLS", "Classic Salted Chips", "Snacks", 20, 30),
    ("COLA-750", "Cola 750ml", "Beverages", 40, 25),
    ("ICECREAM-VAN", "Vanilla Ice Cream 700ml", "Frozen", 199, 6),
    ("DETERGENT-1KG", "Detergent Powder 1kg", "Household", 130, 8),
]


def run():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    random.seed(42)  # same "random" data every time
    db = SessionLocal()
    try:
        stores = [models.Store(name=n, city=c) for n, c in STORES]
        products = [
            models.Product(sku=s, name=n, category=cat, price=p, reorder_level=r)
            for s, n, cat, p, r in PRODUCTS
        ]
        db.add_all(stores + products)
        db.commit()

        for store in stores:
            for product in products:
                received = random.randint(product.reorder_level, product.reorder_level * 4)
                services.receive_stock(db, schemas.StockChange(
                    store_id=store.id, product_id=product.id, quantity=received,
                    note="Opening stock from supplier",
                ))
                # Simulate a day of orders; some items will dip below reorder level.
                sold = random.randint(0, received)
                if sold:
                    services.sell_stock(db, schemas.StockChange(
                        store_id=store.id, product_id=product.id, quantity=sold, note="Customer orders",
                    ))
        print(f"Seeded {len(stores)} stores and {len(products)} products.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
