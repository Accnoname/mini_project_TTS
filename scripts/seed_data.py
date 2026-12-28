import argparse
from decimal import Decimal
from sqlmodel import Session, select
from database import engine
from models.catalog import Category, Product
from services.catalog import bump_catalog_version, invalidate_products
from services.rbac import seed_roles


def main():
    parser = argparse.ArgumentParser(description="Idempotent demo seed (never deletes existing data)")
    parser.add_argument("--products", type=int, default=1000)
    args = parser.parse_args()
    if not 0 <= args.products <= 100000:
        parser.error("--products must be between 0 and 100000")
    with Session(engine) as db:
        seed_roles(db)
        category = db.exec(select(Category).where(Category.slug == "demo-groceries")).first()
        if category is None:
            category = Category(name="Demo Groceries", slug="demo-groceries")
            db.add(category)
            db.flush()
        children = []
        for number in range(10):
            child = db.exec(select(Category).where(Category.slug == f"demo-group-{number}")).first()
            if child is None:
                child = Category(name=f"Demo group {number}", slug=f"demo-group-{number}", parent_id=category.id)
                db.add(child)
                db.flush()
            children.append(child.id)
        existing = set(db.exec(select(Product.sku).where(Product.sku.like("DEMO-%"))).all())
        added = 0
        for number in range(1, args.products + 1):
            sku = f"DEMO-{number:06d}"
            if sku in existing:
                continue
            db.add(Product(sku=sku, name=f"Demo product {number:06d}", slug=f"demo-product-{number:06d}",
                           price=Decimal("25000.00"), cost_price=Decimal("18000.00"), category_id=children[number % 10],
                           stock=100, attributes={"unit": "item", "demo": True}))
            added += 1
        old = bump_catalog_version(db) if added else None
        db.commit()
        if old is not None:
            invalidate_products(old)
    print(f"Added {added} demo products; existing rows preserved.")


if __name__ == "__main__":
    main()
