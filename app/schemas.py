"""
Schemas = the shape of data going IN and OUT of the API.

Pydantic checks every request for us (e.g. "price must be > 0"), so bad data
never reaches the database.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .models import MovementType


# ---------- Stores ----------
class StoreCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["Koramangala Dark Store"])
    city: str = Field(min_length=1, max_length=100, examples=["Bengaluru"])


class StoreOut(StoreCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ---------- Products ----------
class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=50, examples=["MILK-AMUL-500"])
    name: str = Field(min_length=1, max_length=200, examples=["Amul Taaza Milk 500ml"])
    category: str = Field(min_length=1, max_length=100, examples=["Dairy"])
    price: float = Field(gt=0, examples=[27.0])
    reorder_level: int = Field(default=10, ge=0)


class ProductUpdate(BaseModel):
    """All fields optional: only send what you want to change."""
    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    price: float | None = Field(default=None, gt=0)
    reorder_level: int | None = Field(default=None, ge=0)


class ProductOut(ProductCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ---------- Stock actions ----------
class StockChange(BaseModel):
    store_id: int
    product_id: int
    quantity: int = Field(gt=0, description="Always positive; the action decides +/-")
    note: str | None = Field(default=None, max_length=255)


class StockAdjust(BaseModel):
    store_id: int
    product_id: int
    quantity_change: int = Field(description="Positive or negative, e.g. -3 for 3 damaged units")
    note: str = Field(min_length=1, max_length=255, description="Reason is required for audits")


class StockTransfer(BaseModel):
    from_store_id: int
    to_store_id: int
    product_id: int
    quantity: int = Field(gt=0)
    note: str | None = Field(default=None, max_length=255)


# ---------- Outputs ----------
class StockOut(BaseModel):
    store_id: int
    store_name: str
    product_id: int
    sku: str
    product_name: str
    category: str
    quantity: int
    reorder_level: int
    is_low: bool


class MovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    store_id: int
    product_id: int
    type: MovementType
    quantity_change: int
    quantity_after: int
    note: str | None
    created_at: datetime


class Summary(BaseModel):
    total_products: int
    total_stores: int
    total_units: int
    inventory_value: float
    low_stock_count: int
    out_of_stock_count: int
