"""Endpoints that read or change stock levels."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas, services
from ..database import get_db

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("", response_model=list[schemas.StockOut])
def list_stock(
    store_id: int | None = None,
    low_only: bool = Query(False, description="Only items at or below reorder level"),
    db: Session = Depends(get_db),
):
    return services.list_stock(db, store_id=store_id, low_only=low_only)


@router.get("/summary", response_model=schemas.Summary)
def get_summary(db: Session = Depends(get_db)):
    return services.summary(db)


@router.post("/receive", response_model=schemas.MovementOut, status_code=201)
def receive(data: schemas.StockChange, db: Session = Depends(get_db)):
    """A supplier delivery arrived at a store."""
    return services.receive_stock(db, data)


@router.post("/sell", response_model=schemas.MovementOut, status_code=201)
def sell(data: schemas.StockChange, db: Session = Depends(get_db)):
    """A customer order was picked. Fails if there isn't enough stock."""
    return services.sell_stock(db, data)


@router.post("/adjust", response_model=schemas.MovementOut, status_code=201)
def adjust(data: schemas.StockAdjust, db: Session = Depends(get_db)):
    """Fix the count after an audit, or write off damaged / expired units."""
    return services.adjust_stock(db, data)


@router.post("/transfer", response_model=list[schemas.MovementOut], status_code=201)
def transfer(data: schemas.StockTransfer, db: Session = Depends(get_db)):
    """Move units from one store to another (all-or-nothing)."""
    return services.transfer_stock(db, data)


@router.get("/movements", response_model=list[schemas.MovementOut])
def list_movements(
    store_id: int | None = None,
    product_id: int | None = None,
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """The audit trail: newest first."""
    stmt = select(models.StockMovement).order_by(models.StockMovement.id.desc()).limit(limit)
    if store_id is not None:
        stmt = stmt.where(models.StockMovement.store_id == store_id)
    if product_id is not None:
        stmt = stmt.where(models.StockMovement.product_id == product_id)
    return db.scalars(stmt).all()
