"""
Database tables.

The 4 core ideas of this system:

  Store          -> a place that holds stock (e.g. a dark store / warehouse)
  Product        -> something we sell, identified by a unique SKU
  Stock          -> how many units of ONE product sit in ONE store right now
  StockMovement  -> every change to stock, ever (the "ledger" / audit trail)

Golden rule: we NEVER edit Stock.quantity directly. Every change goes through
a StockMovement, so we can always answer "why is this number what it is?".
"""
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MovementType(str, Enum):
    RECEIVE = "RECEIVE"            # supplier delivery arrives (+)
    SALE = "SALE"                  # customer order picked (-)
    TRANSFER_OUT = "TRANSFER_OUT"  # sent to another store (-)
    TRANSFER_IN = "TRANSFER_IN"    # received from another store (+)
    ADJUSTMENT = "ADJUSTMENT"      # stock count correction, damage, expiry (+/-)


class Store(Base):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    city: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100), index=True)
    price: Mapped[float] = mapped_column()  # selling price in INR
    # When stock in a store drops to this level or below, we flag it for reorder.
    reorder_level: Mapped[int] = mapped_column(Integer, default=10)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Stock(Base):
    __tablename__ = "stock"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_store_product"),
        # Safety net at the database level: stock can never go negative.
        CheckConstraint("quantity >= 0", name="ck_quantity_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    store: Mapped[Store] = relationship()
    product: Mapped[Product] = relationship()


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    type: Mapped[MovementType] = mapped_column(SAEnum(MovementType))
    # Positive = stock added, negative = stock removed.
    quantity_change: Mapped[int] = mapped_column(Integer)
    # Stock level right after this movement. Makes debugging much easier.
    quantity_after: Mapped[int] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    store: Mapped[Store] = relationship()
    product: Mapped[Product] = relationship()
