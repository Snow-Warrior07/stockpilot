"""
Business logic lives here — NOT in the API routes.

Why? Routes only translate HTTP <-> Python. Keeping the rules here means the
same logic can later be reused by a background job, a CLI, or a mobile app API.

Every stock change goes through `_apply_movement`, which:
  1. locks the stock row (so two orders can't sell the last unit twice)
  2. checks we won't go below zero
  3. updates the quantity
  4. writes a StockMovement row (audit trail)
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas
from .models import MovementType


class InventoryError(Exception):
    """A business-rule problem (e.g. not enough stock). Shown to the user as a 400."""


class NotFoundError(Exception):
    """Something the request refers to doesn't exist. Shown as a 404."""


# ---------- helpers ----------
def _get_or_404(db: Session, model, obj_id: int):
    obj = db.get(model, obj_id)
    if obj is None:
        raise NotFoundError(f"{model.__name__} {obj_id} not found")
    return obj


def _get_stock_row(db: Session, store_id: int, product_id: int) -> models.Stock:
    """Fetch (and lock) the stock row, creating it at 0 if it doesn't exist yet."""
    _get_or_404(db, models.Store, store_id)
    _get_or_404(db, models.Product, product_id)

    stmt = (
        select(models.Stock)
        .where(models.Stock.store_id == store_id, models.Stock.product_id == product_id)
        # Row lock on PostgreSQL; SQLite ignores it (it locks the whole DB on write anyway).
        .with_for_update()
    )
    stock = db.scalars(stmt).first()
    if stock is None:
        stock = models.Stock(store_id=store_id, product_id=product_id, quantity=0)
        db.add(stock)
        db.flush()
    return stock


def _apply_movement(
    db: Session, store_id: int, product_id: int, change: int, mtype: MovementType, note: str | None
) -> models.StockMovement:
    stock = _get_stock_row(db, store_id, product_id)
    new_qty = stock.quantity + change
    if new_qty < 0:
        raise InventoryError(
            f"Not enough stock: have {stock.quantity}, tried to remove {abs(change)}"
        )
    stock.quantity = new_qty
    movement = models.StockMovement(
        store_id=store_id,
        product_id=product_id,
        type=mtype,
        quantity_change=change,
        quantity_after=new_qty,
        note=note,
    )
    db.add(movement)
    return movement


# ---------- stock actions (each is one database transaction) ----------
def receive_stock(db: Session, data: schemas.StockChange) -> models.StockMovement:
    m = _apply_movement(db, data.store_id, data.product_id, +data.quantity, MovementType.RECEIVE, data.note)
    db.commit()
    return m


def sell_stock(db: Session, data: schemas.StockChange) -> models.StockMovement:
    m = _apply_movement(db, data.store_id, data.product_id, -data.quantity, MovementType.SALE, data.note)
    db.commit()
    return m


def adjust_stock(db: Session, data: schemas.StockAdjust) -> models.StockMovement:
    if data.quantity_change == 0:
        raise InventoryError("Adjustment cannot be zero")
    m = _apply_movement(
        db, data.store_id, data.product_id, data.quantity_change, MovementType.ADJUSTMENT, data.note
    )
    db.commit()
    return m


def transfer_stock(db: Session, data: schemas.StockTransfer) -> list[models.StockMovement]:
    """Move stock between stores. Both sides succeed together or fail together."""
    if data.from_store_id == data.to_store_id:
        raise InventoryError("Source and destination store must be different")
    try:
        out_m = _apply_movement(
            db, data.from_store_id, data.product_id, -data.quantity, MovementType.TRANSFER_OUT, data.note
        )
        in_m = _apply_movement(
            db, data.to_store_id, data.product_id, +data.quantity, MovementType.TRANSFER_IN, data.note
        )
        db.commit()
    except Exception:
        db.rollback()  # undo the half-done transfer
        raise
    return [out_m, in_m]


# ---------- read / reports ----------
def list_stock(
    db: Session, store_id: int | None = None, low_only: bool = False
) -> list[schemas.StockOut]:
    stmt = (
        select(models.Stock, models.Store, models.Product)
        .join(models.Store, models.Stock.store_id == models.Store.id)
        .join(models.Product, models.Stock.product_id == models.Product.id)
        .order_by(models.Store.name, models.Product.name)
    )
    if store_id is not None:
        stmt = stmt.where(models.Stock.store_id == store_id)
    if low_only:
        stmt = stmt.where(models.Stock.quantity <= models.Product.reorder_level)

    return [
        schemas.StockOut(
            store_id=store.id,
            store_name=store.name,
            product_id=product.id,
            sku=product.sku,
            product_name=product.name,
            category=product.category,
            quantity=stock.quantity,
            reorder_level=product.reorder_level,
            is_low=stock.quantity <= product.reorder_level,
        )
        for stock, store, product in db.execute(stmt).all()
    ]


def summary(db: Session) -> schemas.Summary:
    """Numbers for the dashboard header. Computed in the database, not in Python, so it scales."""
    total_units, inventory_value = db.execute(
        select(
            func.coalesce(func.sum(models.Stock.quantity), 0),
            func.coalesce(func.sum(models.Stock.quantity * models.Product.price), 0),
        ).join(models.Product, models.Stock.product_id == models.Product.id)
    ).one()
    low = db.scalar(
        select(func.count())
        .select_from(models.Stock)
        .join(models.Product, models.Stock.product_id == models.Product.id)
        .where(models.Stock.quantity <= models.Product.reorder_level)
    )
    out = db.scalar(select(func.count()).select_from(models.Stock).where(models.Stock.quantity == 0))
    return schemas.Summary(
        total_products=db.scalar(select(func.count()).select_from(models.Product)),
        total_stores=db.scalar(select(func.count()).select_from(models.Store)),
        total_units=int(total_units),
        inventory_value=round(float(inventory_value), 2),
        low_stock_count=low,
        out_of_stock_count=out,
    )
