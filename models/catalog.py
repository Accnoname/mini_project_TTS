from decimal import Decimal
from sqlalchemy import CheckConstraint, Column, Enum, Index, JSON, Numeric, Text
from sqlmodel import Field, Relationship, SQLModel
from models.user_models import Timestamps


class Category(Timestamps, table=True):
    __tablename__ = "categories"
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=150)
    slug: str = Field(max_length=191, unique=True)
    description: str | None = Field(default=None, sa_column=Column(Text))
    parent_id: int | None = Field(default=None, foreign_key="categories.id", index=True, ondelete="RESTRICT")
    parent: "Category" = Relationship(sa_relationship_kwargs={"remote_side": "Category.id"})


class Product(Timestamps, table=True):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("price >= 0 AND cost_price >= 0", name="ck_product_prices"),
        CheckConstraint("stock >= 0", name="ck_product_stock"),
        Index("ix_products_category_status_id", "category_id", "status", "id"),
        Index("ix_products_status_id", "status", "id"),
    )
    id: int | None = Field(default=None, primary_key=True)
    sku: str = Field(max_length=100, unique=True)
    name: str = Field(max_length=255)
    slug: str = Field(max_length=191, unique=True)
    description: str | None = Field(default=None, sa_column=Column(Text))
    price: Decimal = Field(sa_column=Column(Numeric(12, 2), nullable=False))
    cost_price: Decimal = Field(default=Decimal("0"), sa_column=Column(Numeric(12, 2), nullable=False, default=0))
    category_id: int = Field(foreign_key="categories.id", ondelete="RESTRICT")
    stock: int = Field(default=0)
    attributes: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    image_url: str | None = Field(default=None, max_length=2048)
    status: str = Field(default="active", sa_column=Column(Enum("active", "inactive", "archived", name="product_status", create_constraint=True), nullable=False, default="active"))


class CatalogState(SQLModel, table=True):
    __tablename__ = "catalog_state"
    id: int = Field(default=1, primary_key=True)
    version: int = Field(default=1)
