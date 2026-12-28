from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from database import SessionDep
from models.catalog import Category, Product
from models.user_models import User
from routers.user import require_permission
from schemas.catalog import CategoryCreate, CategoryPublic, ProductCreate, ProductPage, ProductPublic, ProductUpdate, Status
from services.catalog import bump_catalog_version, invalidate_products, list_products

router = APIRouter(tags=["catalog"])
Creator = Annotated[User, Depends(require_permission("products.create"))]
Editor = Annotated[User, Depends(require_permission("products.update"))]
Deleter = Annotated[User, Depends(require_permission("products.delete"))]


def category_exists(db, category_id):
    if db.get(Category, category_id) is None:
        raise HTTPException(422, "Category does not exist")


def product_or_404(db, product_id):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    return product


def commit_product(db):
    try:
        old = bump_catalog_version(db)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "SKU or slug already exists, or invalid category") from None
    invalidate_products(old)


@router.get("/categories", response_model=list[CategoryPublic])
def categories(session: SessionDep, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=100)):
    return session.exec(select(Category).order_by(Category.id).offset(offset).limit(limit)).all()


@router.post("/categories", response_model=CategoryPublic, status_code=201)
def create_category(data: CategoryCreate, session: SessionDep,
                    _user: Annotated[User, Depends(require_permission("categories.create"))]):
    if data.parent_id is not None:
        category_exists(session, data.parent_id)
    category = Category(**data.model_dump())
    session.add(category)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Category slug already exists or parent was removed") from None
    session.refresh(category)
    return category


@router.get("/products", response_model=ProductPage)
def products(session: SessionDep, response: Response,
             page: int = Query(1, ge=1, le=10000), size: int = Query(20, ge=1, le=100),
             category_id: int | None = Query(None, gt=0), search: str | None = Query(None, max_length=100),
             status: Status | None = None):
    result, cache_status, elapsed = list_products(session, page, size, category_id, search, status)
    response.headers["X-Cache"] = cache_status
    response.headers["X-Query-Ms"] = f"{elapsed:.3f}"
    return result


@router.get("/products/{product_id}", response_model=ProductPublic)
def product(product_id: int, session: SessionDep):
    return product_or_404(session, product_id)


@router.post("/products", response_model=ProductPublic, status_code=201)
def create_product(data: ProductCreate, session: SessionDep, _user: Creator):
    category_exists(session, data.category_id)
    values = data.model_dump()
    if values["image_url"] is not None:
        values["image_url"] = str(values["image_url"])
    row = Product(**values)
    session.add(row)
    commit_product(session)
    session.refresh(row)
    return row


@router.patch("/products/{product_id}", response_model=ProductPublic)
def update_product(product_id: int, data: ProductUpdate, session: SessionDep, _user: Editor):
    # Serialize modifications of one row, including concurrent delete.
    row = session.exec(select(Product).where(Product.id == product_id).with_for_update()).first()
    if row is None:
        raise HTTPException(404, "Product not found")
    values = data.model_dump(exclude_unset=True)
    if "category_id" in values:
        category_exists(session, values["category_id"])
    if values.get("image_url") is not None:
        values["image_url"] = str(values["image_url"])
    for key, value in values.items():
        setattr(row, key, value)
    session.add(row)
    commit_product(session)
    session.refresh(row)
    return row


@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, session: SessionDep, _user: Deleter):
    row = session.exec(select(Product).where(Product.id == product_id).with_for_update()).first()
    if row is None:
        raise HTTPException(404, "Product not found")
    session.delete(row)
    commit_product(session)
    return Response(status_code=204)
