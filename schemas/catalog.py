from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Slug = Annotated[str, Field(min_length=1, max_length=191, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]
Status = Literal["active", "inactive", "archived"]


class CategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=150)
    slug: Slug
    description: str | None = None
    parent_id: int | None = Field(default=None, gt=0)


class CategoryPublic(CategoryCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    sku: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    slug: Slug
    description: str | None = None
    price: Money
    cost_price: Money = Decimal("0")
    category_id: int = Field(gt=0)
    stock: int = Field(default=0, ge=0, le=2147483647)
    attributes: dict = Field(default_factory=dict)
    image_url: HttpUrl | None = Field(default=None, max_length=2048)
    status: Status = "active"


class ProductUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    sku: str | None = Field(default=None, min_length=1, max_length=100)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    slug: Slug | None = None
    description: str | None = None
    price: Money | None = None
    cost_price: Money | None = None
    category_id: int | None = Field(default=None, gt=0)
    stock: int | None = Field(default=None, ge=0, le=2147483647)
    attributes: dict | None = None
    image_url: HttpUrl | None = Field(default=None, max_length=2048)
    status: Status | None = None

    @model_validator(mode="before")
    @classmethod
    def reject_nulls(cls, data):
        if isinstance(data, dict):
            for key, value in data.items():
                if value is None and key not in ("description", "image_url"):
                    raise ValueError(f"{key} cannot be null")
            if not data:
                raise ValueError("At least one field is required")
        return data


class ProductPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    name: str
    slug: str
    description: str | None
    price: Decimal
    cost_price: Decimal
    category_id: int
    stock: int
    attributes: dict
    image_url: str | None
    status: Status
    created_at: datetime
    updated_at: datetime


class ProductPage(BaseModel):
    items: list[ProductPublic]
    total: int
    page: int
    size: int
